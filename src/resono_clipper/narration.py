"""Bounded natural-narration drafts: Gemini direction, Gemini TTS, and local rendering."""

from __future__ import annotations

import base64
import math
from dataclasses import dataclass
import hashlib
import json
import logging
from pathlib import Path
import subprocess
import time
from typing import Callable, Protocol
import wave

from pydantic import BaseModel, Field, ValidationError

from .captions import TimedNarrationCaption, write_ass_captions, write_timed_narration_captions
from .config import Settings
from .editorial import ContextSelection, EditorialError, EditorialLedgerService
from .frame_manifest import FrameManifestError, ensure_source_frame_manifest, save_visible_actions
from .models import (
    CandidateRevisionHistory,
    NarrationBeat,
    EditorialAudioPolicy,
    EditorialBrief,
    EditorialCaptionPolicy,
    EditorialProjectStatus,
    NarrationArtifacts,
    NarrationDeliveryStyle,
    NarrationDraft,
    NarrationPlan,
    NarrationRequest,
    NarrationVoice,
    ProjectState,
    ProjectStatus,
    ProviderFailureCategory,
    ProviderFailureRecord,
    ProviderUsage,
    ResearchCitation,
    RevisionEvidence,
    RevisionEvidenceKind,
    RevisionEvidenceSupport,
    RevisionVersion,
    Stage,
    SourceFrameManifest,
    TranscriptWord,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore, write_json_atomic
from .reframe import analyze_framing
from .render import FFmpegFullRenderer, FFmpegPreviewRenderer, FramingAnalyzer, PreviewRenderer, RenderError, render_log_path
from .revise import (
    EditorialResolutionError,
    _gemini_api_key,
    _project_source_path,
    _provider_usage,
    _remote_state_name,
    _validation_summary,
    _verify_source_hash,
)
from .transcribe import FasterWhisperTranscriber, NoUsableSpeechError, Transcriber, TranscriptionError, load_transcript


PCM_SAMPLE_RATE = 24_000
PCM_SAMPLE_WIDTH = 2
PCM_CHANNELS = 1
MIN_NARRATION_WORDS = 12
MAX_NARRATION_CHARACTERS = 600
MAX_NARRATION_SHARE = 0.90
NATURAL_PACING_TOLERANCE_SECONDS = 0.75
MIN_NATURAL_TEMPO = 0.82
MAX_NATURAL_TEMPO = 1.18
MAX_PLAN_SELF_CORRECTIONS = 2
MAX_TTS_REQUESTS_PER_DRAFT = 8


logger = logging.getLogger(__name__)

Runner = Callable[..., subprocess.CompletedProcess[str]]
Sleeper = Callable[[float], None]
Clock = Callable[[], float]


class NarrationError(EditorialResolutionError):
    """A user-safe narration/TTS failure that never changes a parent clip."""


class GeminiNarrationError(NarrationError):
    def __init__(self, message: str, deletion_warning: str | None = None) -> None:
        super().__init__(message)
        self.deletion_warning = deletion_warning


class NarrationPacingGateError(NarrationError):
    """A measured TTS timing failure Gemini can correct by replanning the beat."""


@dataclass
class TTSRequestBudget:
    used: int = 0
    maximum: int = MAX_TTS_REQUESTS_PER_DRAFT


@dataclass(frozen=True)
class NarrationPlanResult:
    plan: NarrationPlan
    usage: ProviderUsage | None = None
    citations: tuple[ResearchCitation, ...] = ()
    research_queries: tuple[str, ...] = ()
    deletion_warning: str | None = None
    interaction_id: str | None = None


@dataclass(frozen=True)
class NarrationCorrectionResult:
    """One active-session correction with an accountable, persisted lesson."""

    plan: NarrationPlan
    failure_explanation: str
    reusable_prompt_instruction: str
    usage: ProviderUsage | None = None
    interaction_id: str | None = None


class _NarrationCorrectionPayload(BaseModel):
    """Provider-only wrapper around a revised plan; never stores private reasoning."""

    failure_explanation: str = Field(min_length=12, max_length=900)
    reusable_prompt_instruction: str = Field(min_length=12, max_length=900)
    plan: NarrationPlan


@dataclass(frozen=True)
class TTSResult:
    pcm: bytes
    usage: ProviderUsage | None = None


@dataclass(frozen=True)
class NarrationUploadDisclosure:
    candidate_id: str
    version_id: str
    source_start: float
    source_end: float
    use_current_research: bool

    @property
    def duration_seconds(self) -> float:
        return self.source_end - self.source_start

    @property
    def tts_request_budget(self) -> int:
        return MAX_TTS_REQUESTS_PER_DRAFT


class GeminiNarrationDirector(Protocol):
    def plan(
        self,
        manifest: SourceFrameManifest,
        frame_paths: list[Path],
        prompt: str,
        use_current_research: bool,
    ) -> NarrationPlanResult:
        """Return one strict plan from the bounded local source-frame manifest."""

    def correct(
        self,
        previous_interaction_id: str,
        prompt: str,
    ) -> NarrationCorrectionResult:
        """Continue the active Gemini planning session after one local gate failure."""


class GeminiTTSClient(Protocol):
    def synthesize(self, script: str, delivery_instruction: str, voice: NarrationVoice) -> TTSResult:
        """Return 24 kHz mono signed-16-bit PCM for one exact reviewed script."""


class GeminiFileNarrationDirector:
    """Image-only Gemini director call with optional Google Search grounding.

    The retained class name keeps the existing injection seam stable.  It no
    longer uploads the selected video: only the compact local frame manifest
    is encoded directly into the one Interaction request.
    """

    def __init__(
        self,
        api_key: str,
        model_name: str,
        client_factory: Callable[..., object] | None = None,
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client_factory = client_factory
    def plan(
        self,
        manifest: SourceFrameManifest,
        frame_paths: list[Path],
        prompt: str,
        use_current_research: bool,
    ) -> NarrationPlanResult:
        client = self._create_client()
        try:
            if len(frame_paths) != len(manifest.sections):
                raise NarrationError("The local source-frame map is incomplete. Create a new voice draft before continuing.")
            input_parts: list[dict[str, str]] = [{"type": "text", "text": prompt}]
            for section, frame_path in zip(manifest.sections, frame_paths, strict=True):
                image_bytes = frame_path.read_bytes()
                if not image_bytes:
                    raise NarrationError("A local source screenshot is unavailable. Create a new voice draft before continuing.")
                input_parts.append(
                    {
                        "type": "image",
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                        "mime_type": "image/jpeg",
                    }
                )
            options: dict[str, object] = {
                "model": self._model_name,
                "input": input_parts,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": narration_plan_response_schema(require_sections=True),
                },
                "generation_config": {"thinking_level": "high"},
            }
            if use_current_research:
                options["tools"] = [{"type": "google_search"}]
            interaction = client.interactions.create(**options)
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise NarrationError("Gemini did not return a usable narration script. Nothing was changed. Try again.")
            return NarrationPlanResult(
                plan=NarrationPlan.model_validate_json(raw_text),
                usage=_provider_usage(interaction),
                citations=tuple(_research_citations(interaction)),
                research_queries=tuple(_research_queries(interaction)),
                interaction_id=_interaction_id(interaction),
            )
        except NarrationError:
            raise
        except ValidationError as error:
            raise NarrationError(
                "Gemini returned an invalid narration plan ("
                + _validation_summary(error)
                + "). Nothing was changed. Try again."
            ) from error
        except OSError as error:
            raise NarrationError("A local source screenshot could not be read. Create a new voice draft before continuing.") from error
        except Exception as error:
            # Keep the UI message safe and concise, while preserving the real
            # provider failure in the local server log for diagnosis.
            logger.exception("Image-only Gemini narration planning failed")
            raise NarrationError(_provider_failure_message(error, "create a narration draft")) from error

    def correct(self, previous_interaction_id: str, prompt: str) -> NarrationCorrectionResult:
        """Ask the same active Gemini session to explain and fix one measured failure."""

        if not previous_interaction_id:
            raise NarrationError("Gemini's active planning session was unavailable for a correction. Nothing was rendered. Try again.")
        client = self._create_client()
        try:
            interaction = client.interactions.create(
                model=self._model_name,
                previous_interaction_id=previous_interaction_id,
                input=[{"type": "text", "text": prompt}],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": narration_correction_response_schema(),
                },
                # Interaction settings do not carry across a continuation.
                generation_config={"thinking_level": "high"},
            )
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise NarrationError("Gemini did not return a usable correction. Nothing was rendered. Try again.")
            payload = _NarrationCorrectionPayload.model_validate_json(raw_text)
            return NarrationCorrectionResult(
                plan=payload.plan,
                failure_explanation=payload.failure_explanation,
                reusable_prompt_instruction=payload.reusable_prompt_instruction,
                usage=_provider_usage(interaction),
                interaction_id=_interaction_id(interaction),
            )
        except NarrationError:
            raise
        except ValidationError as error:
            raise NarrationError(
                "Gemini returned an invalid self-correction ("
                + _validation_summary(error)
                + "). Nothing was rendered. Try again."
            ) from error
        except Exception as error:
            logger.exception("Gemini narration self-correction failed")
            raise NarrationError(_provider_failure_message(error, "correct the narration plan")) from error

    def _create_client(self) -> object:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise NarrationError("The Gemini client package is unavailable. Re-run run.sh and try again.") from error
            factory = genai.Client
        try:
            return factory(api_key=self._api_key)
        except Exception as error:
            raise NarrationError("Gemini could not be prepared. Try again.") from error



class GeminiNaturalTTSClient:
    """Natural built-in Gemini speech for the exact already-validated narration text."""

    def __init__(self, api_key: str, model_name: str, client_factory: Callable[..., object] | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client_factory = client_factory

    def synthesize(self, script: str, delivery_instruction: str, voice: NarrationVoice) -> TTSResult:
        client = self._create_client()
        prompt = "\n".join(
            [
                "Read exactly the script below once. Do not add an introduction, closing, music, sound effects, or extra words.",
                "Delivery direction: " + delivery_instruction,
                "Script: " + script,
            ]
        )
        try:
            interaction = client.interactions.create(
                model=self._model_name,
                input=prompt,
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": voice.value}]},
            )
            output_audio = getattr(interaction, "output_audio", None)
            encoded = getattr(output_audio, "data", None)
            if not isinstance(encoded, str) or not encoded:
                raise NarrationError("Gemini did not return usable narration audio. Nothing was changed. Try again.")
            pcm = base64.b64decode(encoded, validate=True)
            if len(pcm) < PCM_SAMPLE_WIDTH * PCM_CHANNELS or len(pcm) % (PCM_SAMPLE_WIDTH * PCM_CHANNELS) != 0:
                raise NarrationError("Gemini returned invalid narration audio. Nothing was changed. Try again.")
            return TTSResult(pcm=pcm, usage=_provider_usage(interaction))
        except NarrationError:
            raise
        except Exception as error:
            raise NarrationError(_provider_failure_message(error, "generate narration audio")) from None

    def _create_client(self) -> object:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise NarrationError("The Gemini client package is unavailable. Re-run run.sh and try again.") from error
            factory = genai.Client
        try:
            return factory(api_key=self._api_key)
        except Exception as error:
            raise NarrationError("Gemini could not be prepared. Try again.") from error


def narration_proxy_path(project_dir: Path, version_id: str) -> Path:
    return project_dir / "editorial" / "proxies" / f"{version_id}-narration-context.mp4"


def _provider_failure_message(error: Exception, action: str) -> str:
    """Preserve actionable provider limits without exposing request internals."""

    detail = str(error).casefold()
    if "429" in detail or "quota" in detail or "rate limit" in detail or "too_many_requests" in detail:
        return (
            "Gemini quota is currently exhausted for this API key. No video was changed. "
            "Check the Gemini rate-limit or billing status, then retry the failed clip."
        )
    return f"Gemini could not {action}. Nothing was changed. Try again."


def narration_audio_path(project_dir: Path, version_id: str, draft_id: str) -> Path:
    return project_dir / "editorial" / "narration" / f"{version_id}-{draft_id}.wav"


def narration_preview_path(project_dir: Path, version_id: str, draft_id: str) -> Path:
    return project_dir / "editorial" / "narration" / f"{version_id}-{draft_id}.mp4"


def narration_correction_record_path(project_dir: Path, version_id: str, draft_id: str) -> Path:
    """A durable local learning record; never a provider session or thought trace."""

    return project_dir / "editorial" / "narration-corrections" / f"{version_id}-{draft_id}.json"


class NarrationService:
    """One explicit local action: source-grounded script → natural TTS → review preview."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        ledger_service: EditorialLedgerService | None = None,
        director_factory: Callable[[str, str], GeminiNarrationDirector] | None = None,
        tts_factory: Callable[[str, str], GeminiTTSClient] | None = None,
        runner: Runner = subprocess.run,
        framing_analyzer: FramingAnalyzer = analyze_framing,
        renderer: PreviewRenderer | None = None,
        full_renderer: FFmpegFullRenderer | None = None,
        narration_transcriber: Transcriber | None = None,
    ) -> None:
        self._store = store
        self._settings = settings
        self._ledger = ledger_service or EditorialLedgerService(store)
        self._director_factory = director_factory or _default_director
        self._tts_factory = tts_factory or _default_tts
        self._runner = runner
        self._framing_analyzer = framing_analyzer
        self._renderer = renderer or FFmpegPreviewRenderer(runner=runner)
        self._full_renderer = full_renderer or FFmpegFullRenderer(runner=runner)
        self._narration_transcriber = narration_transcriber or FasterWhisperTranscriber()

    def disclosure(self, project_id: str, candidate_id: str, request: NarrationRequest) -> NarrationUploadDisclosure:
        _project, _history, version = self._inputs(project_id, candidate_id)
        return NarrationUploadDisclosure(
            candidate_id=candidate_id,
            version_id=version.id,
            source_start=version.source_start,
            source_end=version.source_end,
            use_current_research=request.use_current_research,
        )

    def begin(self, project_id: str, candidate_id: str, request: NarrationRequest) -> tuple[ProjectState, bool]:
        _gemini_api_key()
        project, _history, _version = self._inputs(project_id, candidate_id)
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
            raise NarrationError("Another local video operation is already running. Wait for it to finish.")
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.NARRATION
        project.active_candidate_id = candidate_id
        project.last_error_candidate_id = None
        project.error = None
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.NARRATING
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str, candidate_id: str, request: NarrationRequest) -> ProjectState:
        try:
            api_key = _gemini_api_key()
            project, history, version = self._inputs(project_id, candidate_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            _verify_source_hash(source_path, project.source.sha256)
            brief = self._ledger.load_brief(project_id)
            manifest = ensure_source_frame_manifest(project_dir, source_path, version, runner=self._runner)
            frame_paths = [project_dir / section.source_frame_path for section in manifest.sections]
            words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
            director = self._director_factory(api_key, self._settings.gemini_director_model)
            use_current_research = request.use_current_research
            initial_prompt = build_narration_prompt(
                project, version, history, brief, request, words, manifest, use_current_research
            )
            plan_result = director.plan(
                manifest,
                frame_paths,
                initial_prompt,
                use_current_research,
            )
            draft_id = _next_draft_id(version)
            correction_path = narration_correction_record_path(project_dir, version.id, draft_id)
            correction_audit: list[dict[str, object]] = []
            tts_cache: dict[tuple[str, str, str], TTSResult] = {}
            tts_budget = TTSRequestBudget()

            def self_correct_after_gate(error: NarrationError) -> NarrationPlanResult:
                """Continue the same Gemini session, save its lesson, and return only a revised plan."""

                if len(correction_audit) >= MAX_PLAN_SELF_CORRECTIONS:
                    _write_narration_correction_record(
                        correction_path,
                        draft_id,
                        initial_prompt,
                        correction_audit,
                        outcome="correction_limit_reached",
                    )
                    raise NarrationError(
                        "Gemini could not pass the narration gate after two self-corrections. "
                        "Its saved learning record explains each failure. Nothing was rendered."
                    )
                rejected = {
                    "plan_attempt": len(correction_audit) + 1,
                    "local_gate_failure": str(error),
                    "rejected_plan": plan_result.plan.model_dump(mode="json"),
                }
                correction_audit.append(rejected)
                _write_narration_correction_record(
                    correction_path,
                    draft_id,
                    initial_prompt,
                    correction_audit,
                    outcome="awaiting_gemini_self_correction",
                )
                correction = director.correct(
                    plan_result.interaction_id or "",
                    build_narration_correction_prompt(str(error), len(correction_audit)),
                )
                rejected["gemini_failure_explanation"] = correction.failure_explanation
                rejected["reusable_prompt_instruction"] = correction.reusable_prompt_instruction
                rejected["revised_plan"] = correction.plan.model_dump(mode="json")
                _write_narration_correction_record(
                    correction_path,
                    draft_id,
                    initial_prompt,
                    correction_audit,
                    outcome="revised_plan_received",
                )
                return NarrationPlanResult(
                    plan=correction.plan,
                    usage=correction.usage,
                    # The initial interaction is the only optional current-web
                    # research turn. A correction reuses that active context,
                    # but does not launch another web search.
                    citations=plan_result.citations,
                    research_queries=plan_result.research_queries,
                    deletion_warning=plan_result.deletion_warning,
                    interaction_id=correction.interaction_id,
                )

            while True:
                try:
                    timed_plan = _canonicalize_timed_evidence(plan_result.plan, version)
                    timed_plan = _complete_frame_section_mapping(timed_plan, manifest)
                    validate_narration_plan(project, version, brief, request, timed_plan, manifest=manifest)
                except NarrationError as error:
                    plan_result = self_correct_after_gate(error)
                    continue
                tts = self._tts_factory(api_key, self._settings.gemini_tts_model)
                try:
                    timed_plan, combined_pcm, tts_results = _synthesize_timed_beats(
                        tts,
                        version,
                        timed_plan,
                        cache=tts_cache,
                        budget=tts_budget,
                    )
                except NarrationPacingGateError as error:
                    plan_result = self_correct_after_gate(error)
                    continue
                break
            manifest = save_visible_actions(project_dir, manifest, timed_plan)
            if correction_audit:
                _write_narration_correction_record(
                    correction_path,
                    draft_id,
                    initial_prompt,
                    correction_audit,
                    outcome="accepted_for_render",
                )
            audio_path = narration_audio_path(project_dir, version.id, draft_id)
            audio_duration = write_pcm_wav(audio_path, combined_pcm)
            draft = NarrationDraft(
                id=draft_id,
                request=request,
                plan=timed_plan,
                estimated_word_count=_word_count(timed_plan.script),
                audio_duration_seconds=audio_duration,
                research_queries=list(plan_result.research_queries),
                citations=list(plan_result.citations),
                script_usage=plan_result.usage,
                tts_usage=tts_results[0].usage if tts_results else None,
                tts_usages=[result.usage for result in tts_results if result.usage is not None],
                artifacts=NarrationArtifacts(
                    audio_path=f"editorial/narration/{audio_path.name}",
                    preview_path=f"editorial/narration/{version.id}-{draft_id}.mp4",
                    caption_path=f"editorial/subtitles/{version.id}-{draft_id}.ass",
                    frame_manifest_path=f"editorial/frame-manifests/{version.id}.json",
                    correction_record_path=(
                        str(correction_path.relative_to(project_dir)) if correction_audit else None
                    ),
                ),
            )
            narration_words = self._generated_narration_words(audio_path)
            self._render_preview(project, source_path, version, brief.audio_policy, draft, narration_words)
            self._append_draft(project, history, version, draft)
            if plan_result.deletion_warning:
                _append_warning(project, plan_result.deletion_warning)
            if Stage.NARRATION not in project.completed_stages:
                project.completed_stages.append(Stage.NARRATION)
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.active_candidate_id = None
            project.error = None
            if project.editorial is not None:
                project.editorial.status = EditorialProjectStatus.REVIEWING
            self._store.save(project)
            return project
        except GeminiNarrationError as error:
            return self._record_failure(project_id, candidate_id, str(error), error.deletion_warning)
        except (NarrationError, EditorialError, FrameManifestError, RenderError, TranscriptionError) as error:
            return self._record_failure(project_id, candidate_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError):
            return self._record_failure(project_id, candidate_id, "The AI voice draft could not be created. Your earlier videos were not changed. Try again.")

    def begin_final_export(self, project_id: str, candidate_id: str, draft_id: str) -> tuple[ProjectState, bool]:
        project, _history, _version, draft = self._draft_inputs(project_id, candidate_id, draft_id)
        if draft.artifacts.output_path:
            return project, False
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
            raise NarrationError("Another local video operation is already running. Wait for it to finish.")
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.EXPORT
        project.active_candidate_id = candidate_id
        project.error = None
        self._store.save(project)
        return project, True

    def run_final_export(self, project_id: str, candidate_id: str, draft_id: str) -> ProjectState:
        try:
            project, history, version, draft = self._draft_inputs(project_id, candidate_id, draft_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            _verify_source_hash(source_path, project.source.sha256)
            brief = self._ledger.load_brief(project_id)
            source_candidate = _candidate_for_version(project, version)
            plan = self._framing_analyzer(source_path, source_candidate, project.source)
            source_candidate = source_candidate.model_copy(update={"framing_mode": plan.mode})
            subtitles = _write_subtitles(project_dir, version, draft)
            narration = project_dir / draft.artifacts.audio_path
            if not narration.is_file():
                raise NarrationError("The approved voice draft is unavailable. Create a new draft before exporting.")
            output = self._settings.output_dir / project.id / f"{version.id}-{draft.id}.mp4"
            self._full_renderer.render(
                source_path,
                source_candidate,
                plan,
                subtitles,
                output,
                render_log_path(project_dir),
                has_audio=project.source.has_audio,
                audio_policy=brief.audio_policy,
                narration_path=narration,
            )
            ledger = self._ledger.load_ledger(project_id)
            stored_version = _stored_version(ledger, history.candidate_id, version.id)
            stored_draft = next(item for item in stored_version.narration_drafts if item.id == draft.id)
            stored_draft.artifacts = stored_draft.artifacts.model_copy(update={"output_path": f"outputs/{output.name}"})
            self._ledger.save_ledger(project_id, ledger)
            project.status = ProjectStatus.COMPLETE
            project.active_stage = None
            project.active_candidate_id = None
            project.error = None
            if project.editorial is not None:
                project.editorial.status = EditorialProjectStatus.READY_FOR_EXPORT
            self._store.save(project)
            return project
        except (NarrationError, EditorialError, RenderError, TranscriptionError) as error:
            return self._record_failure(project_id, candidate_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError):
            return self._record_failure(project_id, candidate_id, "The approved narrated video could not be created. Try again.")

    def _inputs(self, project_id: str, candidate_id: str) -> tuple[ProjectState, CandidateRevisionHistory, RevisionVersion]:
        project = self._store.load(project_id)
        if project.editorial is None or candidate_id not in project.editorial.selected_candidate_ids:
            raise NarrationError("Continue to Phase 2 with this kept clip before creating an AI voice draft.")
        history = self._ledger.load_history(project_id, candidate_id)
        if history is None or not history.versions:
            raise NarrationError("This clip has no local editorial version yet.")
        return project, history, history.versions[-1]

    def _draft_inputs(self, project_id: str, candidate_id: str, draft_id: str) -> tuple[ProjectState, CandidateRevisionHistory, RevisionVersion, NarrationDraft]:
        project, history, version = self._inputs(project_id, candidate_id)
        try:
            draft = next(item for item in version.narration_drafts if item.id == draft_id)
        except StopIteration as error:
            raise NarrationError("That AI voice draft is no longer available.") from error
        return project, history, version, draft

    def learning_record(self, project_id: str, candidate_id: str, draft_id: str) -> dict[str, object]:
        """Return the human-readable part of a saved correction lesson, if this draft needed one."""

        project, _history, _version, draft = self._draft_inputs(project_id, candidate_id, draft_id)
        relative_path = draft.artifacts.correction_record_path
        if not relative_path:
            return {"available": False}
        try:
            value = json.loads((self._store.project_dir(project.id) / relative_path).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as error:
            raise NarrationError("The saved AI learning record is unavailable for this draft.") from error
        if not isinstance(value, dict) or not isinstance(value.get("initial_prompt"), str) or not isinstance(value.get("attempts"), list):
            raise NarrationError("The saved AI learning record is invalid for this draft.")
        attempts: list[dict[str, object]] = []
        for item in value["attempts"]:
            if not isinstance(item, dict):
                continue
            attempts.append(
                {
                    "plan_attempt": item.get("plan_attempt"),
                    "local_gate_failure": item.get("local_gate_failure"),
                    "gemini_failure_explanation": item.get("gemini_failure_explanation"),
                    "reusable_prompt_instruction": item.get("reusable_prompt_instruction"),
                }
            )
        return {
            "available": True,
            "outcome": value.get("outcome"),
            "initial_prompt": value["initial_prompt"],
            "attempts": attempts,
        }

    def _render_preview(
        self,
        project: ProjectState,
        source_path: Path,
        version: RevisionVersion,
        audio_policy: EditorialAudioPolicy,
        draft: NarrationDraft,
        narration_words: list[TranscriptWord] | None = None,
    ) -> None:
        project_dir = self._store.project_dir(project.id)
        candidate = _candidate_for_version(project, version)
        framing = self._framing_analyzer(source_path, candidate, project.source)
        candidate = candidate.model_copy(update={"framing_mode": framing.mode})
        subtitles = _write_subtitles(project_dir, version, draft, narration_words=narration_words)
        audio = project_dir / draft.artifacts.audio_path
        output = project_dir / draft.artifacts.preview_path
        self._renderer.render(
            source_path,
            candidate,
            framing,
            subtitles,
            output,
            render_log_path(project_dir),
            has_audio=project.source.has_audio,
            audio_policy=audio_policy,
            narration_path=audio,
        )

    def _generated_narration_words(self, audio_path: Path) -> list[TranscriptWord]:
        """Align generated voice locally; caption rhythm never depends on guessed timings."""

        try:
            result = self._narration_transcriber.transcribe(audio_path, self._settings.whisper_model)
        except (NoUsableSpeechError, TranscriptionError):
            # The clean beat headline remains a safe fallback. A provider or
            # local alignment problem cannot silently invent word timings.
            return []
        return [word for segment in result.segments for word in segment.words]

    def _append_draft(
        self,
        project: ProjectState,
        history: CandidateRevisionHistory,
        version: RevisionVersion,
        draft: NarrationDraft,
    ) -> None:
        ledger = self._ledger.load_ledger(project.id)
        stored = _stored_version(ledger, history.candidate_id, version.id)
        if len(stored.narration_drafts) >= 8:
            raise NarrationError("This clip already has eight saved voice drafts. Review or remove one before creating another.")
        stored.narration_drafts.append(draft)
        self._ledger.save_ledger(project.id, ledger)

    def _record_failure(
        self,
        project_id: str,
        candidate_id: str,
        message: str,
        deletion_warning: str | None = None,
    ) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.REVIEW
        project.active_stage = None
        project.active_candidate_id = None
        project.last_error_candidate_id = candidate_id
        project.error = message
        if "gemini" in message.casefold():
            quota = "quota" in message.casefold() or "rate-limit" in message.casefold()
            project.last_provider_failure = ProviderFailureRecord(
                operation="narration",
                candidate_id=candidate_id,
                model=self._settings.gemini_tts_model if "audio" in message.casefold() else self._settings.gemini_director_model,
                http_status=429 if quota else None,
                category=(
                    ProviderFailureCategory.QUOTA_OR_RATE_LIMIT
                    if quota
                    else ProviderFailureCategory.PROVIDER_UNAVAILABLE
                ),
            )
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.FAILED
        if deletion_warning:
            _append_warning(project, deletion_warning)
        self._store.save(project)
        return project


def build_narration_prompt(
    project: ProjectState,
    version: RevisionVersion,
    history: CandidateRevisionHistory,
    brief: EditorialBrief,
    request: NarrationRequest,
    words: list[TranscriptWord],
    manifest: SourceFrameManifest,
    use_current_research: bool,
) -> str:
    """Give the director compact image/time context, not a request to invent claims."""

    relevant_words = [word for word in words if word.end > version.source_start and word.start < version.source_end]
    safe_notes = [
        {"intent": note.intent.value, "source_time": round(note.source_time, 2), "text": note.text.strip()}
        for note in history.notes
        if note.version_id == version.id
    ]
    max_words = _max_words(version)
    min_words = _min_flow_words(version)
    return "\n".join(
        [
            "You are a meticulous short-video creative director. Analyze only the ordered uploaded source screenshots and supplied local brief. The images are a compact sequence from one bounded short, not unrelated examples.",
            "Return only JSON matching the response schema. Do not include analysis, hidden reasoning, markdown, code, a transcript, or extra text.",
            "Read the ordered frame manifest before writing. Build an end-to-end edit for the user's stated outcome that follows the visible action in order: open on what first appears, move with each labeled section, and close on the final visible state. Do not describe an action before its source frame/time or keep speaking after the visible sequence has ended.",
            "Write one natural narration that makes this exact clip understandable to its stated audience. Open quickly, explain only visible/source-supported value, and end with the supplied CTA only when it is supported by the brief.",
            "Every factual product claim must be visibly supported by the uploaded clip or explicitly listed in approved_claims. Do not promise results, views, savings, speed, integrations, or capabilities that are not supported.",
            "This narration is a new voiceover layer. Never pretend it is a transcript or words spoken in the source.",
            f"Use between {min_words} and {max_words} words. The narration must flow across the entire clip, not end early.",
            "Return exactly 4 ordered beats. Each beat must last 9–11 seconds and include: absolute source_start/source_end, ordered section_ids from the frame manifest covering that beat, a concise visible_action describing the visible action across those sections, exact spoken_text of 17–19 words, caption_text, emphasized_text, caption_mode, and placement top or bottom. This word range is deliberate: leave room for natural voice pacing and visible screen changes; do not cram extra clauses into a beat. You are the creative director: choose one of these treatments per beat based on visual importance, pacing, and readable screen space: caption_mode='none' with caption_text='' and emphasized_text='' for no overlay; 'phrase' to show one 3–9-word phrase only while it is spoken; 'word_sequence' to show that chosen phrase one word at a time at the matching spoken-word timing; or 'hold_to_beat_end' to show the phrase from when it is spoken until the end of that beat's audio. Otherwise caption_text must be an exact contiguous 3–9-word phrase from that beat's spoken_text (72 characters or fewer), and emphasized_text must be one exact word inside it. There is no default caption density: use the treatment only when it improves attention or understanding. Choose placement that avoids visible app headers, controls, and active text. Never use a disconnected headline.",
            "Timing is a hard requirement: first beat starts within 1.0 second of clip opening; final beat ends in the final 2.0 seconds; beats cannot overlap; planned gaps must stay at or under 1.25 seconds. Write enough spoken words for each beat to naturally fill its visual interval. A pause is allowed only between visible screen actions, never as dead air.",
            f"Use this exact built-in voice: {request.voice.value}. Make delivery_instruction specific to pacing, tone, and emphasis, but do not request voice imitation.",
            "Every evidence item must use absolute source seconds inside the clip and supports='narration'.",
            "Current-web research enabled: " + ("yes; use it only for audience/platform style, cite no product facts from it" if use_current_research else "no; do not assume current trends"),
            "Source hash: " + project.source.sha256,
            f"Candidate/version: {version.id}",
            f"Clip source range: {version.source_start:.2f}s–{version.source_end:.2f}s",
            "Frame manifest (the uploaded images appear in this exact order): " + json.dumps(
                [
                    {
                        "section_id": section.id,
                        "source_start": section.source_start,
                        "source_end": section.source_end,
                        "candidate_start": section.candidate_start,
                        "candidate_end": section.candidate_end,
                        "sample_source_time": section.sample_source_time,
                        "selection_reason": section.selection_reason.value,
                    }
                    for section in manifest.sections
                ],
                ensure_ascii=False,
            ),
            "User request: " + project.request.description,
            "Editorial brief: " + json.dumps(
                {
                    "audience": brief.audience,
                    "business_goal": brief.business_goal,
                    "outcome_type": brief.outcome_type,
                    "strategy_summary": brief.strategy_summary or project.request.strategy_summary,
                    "platforms": brief.platforms,
                    "brand_voice": brief.brand_voice,
                    "call_to_action": brief.call_to_action,
                    "approved_claims": brief.approved_claims,
                    "prohibited_claims": brief.prohibited_claims,
                    "required_terms": brief.required_terms,
                    "avoided_terms": brief.avoided_terms,
                },
                ensure_ascii=False,
            ),
            "Requested voice style: " + request.delivery_style.value,
            "This clip's saved creative direction: " + json.dumps(
                {
                    "audience": request.audience.strip(),
                    "narration_direction": request.extra_direction.strip(),
                    "on_screen_text_direction": request.text_direction.strip(),
                },
                ensure_ascii=False,
            ),
            "Saved notes: " + json.dumps(safe_notes, ensure_ascii=False),
            "Relevant local words: " + (
                " ".join(f"[{word.start:.2f}-{word.end:.2f}] {word.text}" for word in relevant_words)
                if relevant_words
                else "No usable local speech exists. Use the visible clip only."
            ),
        ]
    )


def validate_narration_plan(
    project: ProjectState,
    version: RevisionVersion,
    brief: EditorialBrief,
    request: NarrationRequest,
    plan: NarrationPlan,
    *,
    manifest: SourceFrameManifest | None = None,
) -> None:
    """Reject claims/styles/timings that would turn a draft into an ungrounded voice overlay."""

    if plan.voice is not request.voice:
        raise NarrationError("Gemini changed the selected voice. Nothing was rendered. Try again.")
    if not plan.beats:
        raise NarrationError("Gemini did not return the required timed visual beats. Nothing was rendered. Try again.")
    count = _word_count(plan.script)
    if count < _min_flow_words(version) or count > _max_words(version):
        raise NarrationError("Gemini wrote a narration that does not fit this short. Nothing was rendered. Try again.")
    if len(plan.beats) != 4:
        raise NarrationError("Gemini did not create exactly four timed visual beats. Nothing was rendered. Try again.")
    lowered = plan.script.casefold()
    prohibited = [item.casefold() for item in brief.prohibited_claims]
    if any(term and term in lowered for term in prohibited):
        raise NarrationError("Gemini used a prohibited claim in the narration. Nothing was rendered.")
    if any(evidence.supports is not RevisionEvidenceSupport.NARRATION for evidence in plan.evidence):
        raise NarrationError("Gemini did not provide narration evidence. Nothing was rendered.")
    for evidence in plan.evidence:
        if evidence.start < version.source_start or evidence.end > version.source_end:
            raise NarrationError("Gemini cited narration evidence outside this clip. Nothing was rendered.")
    if "say exactly what" in lowered or "transcript" in lowered:
        raise NarrationError("Gemini tried to present narration as source speech. Nothing was rendered.")
    _validate_timed_beats(version, plan.beats)
    if manifest is not None:
        _validate_frame_sections(version, plan.beats, manifest)


def _canonicalize_timed_evidence(plan: NarrationPlan, version: RevisionVersion) -> NarrationPlan:
    """Normalize a bounded proxy's relative beats, then persist only those source-bound visual ranges."""

    if not plan.beats:
        return plan
    duration = version.source_end - version.source_start
    relative_proxy_times = all(
        0 <= beat.source_start < beat.source_end <= duration + 0.001
        for beat in plan.beats
    ) and version.source_start > 0
    beats = [
        beat.model_copy(
            update={
                "source_start": round(beat.source_start + version.source_start, 3),
                "source_end": round(beat.source_end + version.source_start, 3),
            }
        )
        if relative_proxy_times
        else beat
        for beat in plan.beats
    ]
    evidence = [
        RevisionEvidence(
            kind=RevisionEvidenceKind.VISUAL,
            start=beat.source_start,
            end=beat.source_end,
            supports=RevisionEvidenceSupport.NARRATION,
        )
        for beat in beats
    ]
    return plan.model_copy(update={"beats": beats, "evidence": evidence})


def _complete_frame_section_mapping(plan: NarrationPlan, manifest: SourceFrameManifest) -> NarrationPlan:
    """Derive complete section coverage from Gemini's chosen source times.

    Gemini still supplies every beat's visual-action label and must reference
    only known section keys.  The exact complete list is deterministic local
    evidence bookkeeping: it prevents a strong creative plan from failing just
    because the model omitted a neighboring frame whose time overlaps the
    declared beat by a fraction of a second.
    """

    known_ids = {section.id for section in manifest.sections}
    completed: list[NarrationBeat] = []
    for beat in plan.beats:
        if any(section_id not in known_ids for section_id in beat.section_ids):
            raise NarrationError("Gemini referenced an unknown visual section. Nothing was rendered. Try again.")
        expected_ids = [
            section.id
            for section in manifest.sections
            if section.source_end > beat.source_start and section.source_start < beat.source_end
        ]
        completed.append(beat.model_copy(update={"section_ids": expected_ids}))
    return plan.model_copy(update={"beats": completed})


def narration_plan_response_schema(*, require_sections: bool = False) -> dict[str, object]:
    """Return Gemini's small structured-output-compatible contract.

    The persisted Pydantic model legitimately has nullable/defaulted runtime
    fields (for example, the measured TTS duration). Google accepts standard
    JSON Schema, but not every model/API revision accepts Pydantic's generated
    ``$defs``/``anyOf`` form. This deliberately tiny wire schema asks Gemini
    only for the creative-plan fields it can know; Pydantic remains the final
    strict validator before any local rendering starts.
    """

    beat_required = [
        "source_start",
        "source_end",
        "spoken_text",
        "caption_text",
        "emphasized_text",
        "placement",
        "caption_mode",
    ]
    if require_sections:
        beat_required.extend(["section_ids", "visible_action"])

    beat_properties: dict[str, object] = {
        "source_start": {"type": "number"},
        "source_end": {"type": "number"},
        "spoken_text": {"type": "string"},
        "caption_text": {"type": "string"},
        "emphasized_text": {"type": "string"},
        "placement": {"type": "string", "enum": ["top", "bottom"]},
        "caption_mode": {"type": "string", "enum": ["none", "phrase", "word_sequence", "hold_to_beat_end"]},
        "section_ids": {"type": "array", "items": {"type": "string"}},
        "visible_action": {"type": "string"},
    }
    evidence_schema: dict[str, object] = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "kind": {"type": "string", "enum": ["transcript", "visual"]},
            "start": {"type": "number"},
            "end": {"type": "number"},
            "supports": {"type": "string", "enum": ["boundary", "overlay", "narration"]},
        },
        "required": ["kind", "start", "end", "supports"],
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "script": {"type": "string"},
            "delivery_instruction": {"type": "string"},
            "voice": {"type": "string", "enum": [voice.value for voice in NarrationVoice]},
            "rationale": {"type": "string"},
            "evidence": {"type": "array", "items": evidence_schema},
            "beats": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": beat_properties,
                    "required": beat_required,
                },
            },
        },
        "required": ["script", "delivery_instruction", "voice", "rationale", "evidence", "beats"],
    }


def narration_correction_response_schema() -> dict[str, object]:
    """Require an accountable lesson and a complete replacement plan in one turn."""

    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "failure_explanation": {"type": "string"},
            "reusable_prompt_instruction": {"type": "string"},
            "plan": narration_plan_response_schema(require_sections=True),
        },
        "required": ["failure_explanation", "reusable_prompt_instruction", "plan"],
    }


def build_narration_correction_prompt(local_gate_failure: str, correction_number: int) -> str:
    """Continue an existing interaction without resending the images or prior plan."""

    return "\n".join(
        [
            "This is a self-correction turn in the same short-video planning session.",
            "Your immediately preceding JSON plan did not pass a deterministic local gate. The original screenshots, brief, prompt, and your prior plan are already active conversation context.",
            "Local gate failure: " + local_gate_failure,
            f"This is correction {correction_number} of {MAX_PLAN_SELF_CORRECTIONS}. Do not repeat the failed choice.",
            "Return only JSON matching the correction schema. Do not reveal chain-of-thought or hidden reasoning.",
            "failure_explanation must be a concise, concrete explanation of why your prior plan caused this exact failure; name the relevant beat, timing, wording, or evidence choice.",
            "reusable_prompt_instruction must be one clear upfront instruction that would have prevented this failure on the first plan and can improve future plans.",
            "plan must be a complete replacement plan, not a patch. It must keep only source-supported claims, cover the visible sequence end to end, obey every original timing/caption constraint, and materially correct the local gate failure.",
            "Do not invoke web research in this correction. Use the evidence already in the active session.",
        ]
    )


def _write_narration_correction_record(
    path: Path,
    draft_id: str,
    initial_prompt: str,
    attempts: list[dict[str, object]],
    *,
    outcome: str,
) -> None:
    """Persist the useful learning loop, never provider IDs or private model thought."""

    write_json_atomic(
        path,
        {
            "schema_version": 1,
            "draft_id": draft_id,
            "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "initial_prompt": initial_prompt,
            "attempts": attempts,
            "outcome": outcome,
            "privacy_note": (
                "This record contains the local prompt, structured plans, local gate findings, and Gemini's concise "
                "failure explanations/reusable instructions. It intentionally excludes provider interaction IDs and private reasoning."
            ),
        },
    )


def _interaction_id(interaction: object) -> str | None:
    value = getattr(interaction, "id", None)
    return value if isinstance(value, str) and value.strip() else None


def _validate_timed_beats(version: RevisionVersion, beats: list[NarrationBeat]) -> None:
    """Keep the TTS and captions tied to the real visual sequence, from first frame to last."""

    clip_duration = version.source_end - version.source_start
    ordered = sorted(beats, key=lambda beat: beat.source_start)
    if ordered != beats:
        raise NarrationError("Gemini returned timed beats out of order. Nothing was rendered. Try again.")
    if beats[0].source_start - version.source_start > 1.0:
        raise NarrationError("Gemini left the opening without narration. Nothing was rendered. Try again.")
    if version.source_end - beats[-1].source_end > 2.0:
        raise NarrationError("Gemini ended narration before the closing visual. Nothing was rendered. Try again.")
    prior_end = version.source_start
    for beat in beats:
        if beat.source_start < version.source_start or beat.source_end > version.source_end:
            raise NarrationError("Gemini timed a narration beat outside this clip. Nothing was rendered.")
        if not 9.0 <= beat.source_end - beat.source_start <= 11.0:
            raise NarrationError("Gemini did not give a narration beat enough visual time. Nothing was rendered. Try again.")
        if not 17 <= _word_count(beat.spoken_text) <= 19:
            raise NarrationError("Gemini did not write enough narration for a full visual beat. Nothing was rendered. Try again.")
        if beat.source_start < prior_end:
            raise NarrationError("Gemini overlapped narration beats. Nothing was rendered. Try again.")
        if beat.source_start - prior_end > 1.25:
            raise NarrationError("Gemini left an unsupported narration gap. Nothing was rendered. Try again.")
        if _word_count(beat.caption_text) > 9:
            raise NarrationError("Gemini made a caption too dense to read. Nothing was rendered. Try again.")
        if beat.caption_text and not _is_contiguous_caption_phrase(beat.caption_text, beat.spoken_text):
            raise NarrationError("Gemini wrote caption text that is not an exact spoken phrase. Nothing was rendered. Try again.")
        prior_end = beat.source_end
    if prior_end - version.source_start > clip_duration + 0.001:
        raise NarrationError("Gemini returned invalid narration timing. Nothing was rendered.")


def _validate_frame_sections(
    version: RevisionVersion,
    beats: list[NarrationBeat],
    manifest: SourceFrameManifest,
) -> None:
    """Keep every narration claim tied to a durable local visual section."""

    if manifest.version_id != version.id or manifest.source_sha256 != version.source_sha256:
        raise NarrationError("The source-frame map does not match this clip version. Nothing was rendered.")
    sections = {section.id: section for section in manifest.sections}
    used: list[str] = []
    for beat in beats:
        if not beat.section_ids or beat.visible_action is None:
            raise NarrationError("Gemini did not label a narration beat with its visual section. Nothing was rendered. Try again.")
        selected = [sections.get(section_id) for section_id in beat.section_ids]
        if any(section is None for section in selected):
            raise NarrationError("Gemini referenced an unknown visual section. Nothing was rendered. Try again.")
        checked = [section for section in selected if section is not None]
        expected_ids = [section.id for section in manifest.sections if section.source_end > beat.source_start and section.source_start < beat.source_end]
        if beat.section_ids != expected_ids:
            raise NarrationError("Gemini did not map a narration beat to every matching visual section. Nothing was rendered. Try again.")
        if beat.source_start < checked[0].source_start - 0.01 or beat.source_end > checked[-1].source_end + 0.01:
            raise NarrationError("Gemini placed narration outside its labeled visual section. Nothing was rendered. Try again.")
        used.extend(beat.section_ids)
    # The exact four beat plan may group multiple neighboring source-manifest
    # sections. It cannot reorder or skip all evidence from any large segment.
    indices = [int(value.removeprefix("section-")) for value in used]
    if indices != sorted(indices):
        raise NarrationError("Gemini described visual sections out of order. Nothing was rendered. Try again.")


def _synthesize_timed_beats(
    tts: GeminiTTSClient,
    version: RevisionVersion,
    plan: NarrationPlan,
    *,
    cache: dict[tuple[str, str, str], TTSResult] | None = None,
    budget: TTSRequestBudget | None = None,
) -> tuple[NarrationPlan, bytes, list[TTSResult]]:
    """Make at most one provider request per exact beat, then correct timing locally."""

    cache = cache if cache is not None else {}
    budget = budget if budget is not None else TTSRequestBudget()
    rendered_beats: list[NarrationBeat] = []
    results: list[TTSResult] = []
    for beat in plan.beats:
        slot_seconds = beat.source_end - beat.source_start
        target_seconds = slot_seconds - 0.15
        delivery = (
            plan.delivery_instruction
            + f" Deliver this clearly and efficiently within its {target_seconds:.1f}-second screen moment. Use normal conversational pacing with no intro, outro, artificial pauses, rushed delivery, or trailing silence."
        )
        cache_key = (beat.spoken_text, plan.voice.value, delivery)
        result = cache.get(cache_key)
        if result is None:
            if budget.used >= budget.maximum:
                raise NarrationPacingGateError(
                    f"This draft reached its visible limit of {budget.maximum} Gemini voice requests. "
                    "Nothing else was requested or rendered. Review the saved correction lesson and try again."
                )
            result = tts.synthesize(beat.spoken_text, delivery, plan.voice)
            budget.used += 1
            cache[cache_key] = result
        result = _recover_timed_tts(tts, plan, beat, target_seconds, result)
        duration = _pcm_duration(result.pcm)
        if duration > slot_seconds:
            raise NarrationPacingGateError(
                f"Gemini narration ran {duration:.1f} seconds for a {slot_seconds:.1f}-second visible screen moment. Nothing was rendered. Try again."
            )
        rendered_beats.append(beat.model_copy(update={"actual_audio_duration_seconds": round(duration, 3)}))
        results.append(result)
    _validate_actual_audio_flow(version, rendered_beats)
    return plan.model_copy(update={"beats": rendered_beats}), _compose_timed_pcm(version, rendered_beats, results), results


def _recover_timed_tts(
    tts: GeminiTTSClient,
    plan: NarrationPlan,
    beat: NarrationBeat,
    target_seconds: float,
    initial: TTSResult,
) -> TTSResult:
    """Use only bounded pitch-preserving local timing correction; never request a hidden re-read."""

    selected = initial
    initial_duration = _pcm_duration(initial.pcm)
    duration = _pcm_duration(selected.pcm)
    if duration <= target_seconds + 0.10 and abs(duration - target_seconds) <= NATURAL_PACING_TOLERANCE_SECONDS:
        return selected
    tempo = duration / target_seconds
    if not MIN_NATURAL_TEMPO <= tempo <= MAX_NATURAL_TEMPO:
        return selected
    return TTSResult(pcm=_pace_pcm(selected.pcm, tempo), usage=selected.usage)


def _pace_pcm(pcm: bytes, tempo: float) -> bytes:
    """Apply a small FFmpeg atempo correction locally; atempo preserves pitch and is never model-controlled."""

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "s16le",
                "-ar",
                str(PCM_SAMPLE_RATE),
                "-ac",
                str(PCM_CHANNELS),
                "-i",
                "pipe:0",
                "-af",
                f"atempo={tempo:.5f}",
                "-f",
                "s16le",
                "pipe:1",
            ],
            input=pcm,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise NarrationError("The local narration pacing check could not run. Nothing was rendered.") from error
    if result.returncode != 0 or not result.stdout:
        raise NarrationError("The local narration pacing check failed. Nothing was rendered.")
    return result.stdout


def _validate_actual_audio_flow(version: RevisionVersion, beats: list[NarrationBeat]) -> None:
    """Reject a natural-sounding segment plan when its returned audio would leave dead air."""

    first_offset = beats[0].source_start - version.source_start
    if first_offset > 1.0:
        raise NarrationPacingGateError("The returned narration starts too late. Nothing was rendered. Try again.")
    last_audio_end = version.source_start
    for beat in beats:
        duration = beat.actual_audio_duration_seconds
        if duration is None:
            raise NarrationPacingGateError("The returned narration timing was unavailable. Nothing was rendered.")
        audio_end = beat.source_start + duration
        if beat.source_start - last_audio_end > 1.25:
            raise NarrationPacingGateError(
                f"The returned narration has a {beat.source_start - last_audio_end:.1f}-second dead-air gap. Nothing was rendered. Try again."
            )
        last_audio_end = audio_end
    if version.source_end - last_audio_end > 2.0:
        raise NarrationPacingGateError("The returned narration finishes before the video. Nothing was rendered. Try again.")


def _compose_timed_pcm(version: RevisionVersion, beats: list[NarrationBeat], results: list[TTSResult]) -> bytes:
    frame_bytes = PCM_SAMPLE_WIDTH * PCM_CHANNELS
    total_frames = math.ceil((version.source_end - version.source_start) * PCM_SAMPLE_RATE)
    composed = bytearray(total_frames * frame_bytes)
    for beat, result in zip(beats, results, strict=True):
        offset_frames = round((beat.source_start - version.source_start) * PCM_SAMPLE_RATE)
        start = offset_frames * frame_bytes
        end = start + len(result.pcm)
        if end > len(composed):
            raise NarrationPacingGateError("The returned narration exceeds this clip. Nothing was rendered.")
        composed[start:end] = result.pcm
    return bytes(composed)


def _pcm_duration(pcm: bytes) -> float:
    frame_bytes = PCM_SAMPLE_WIDTH * PCM_CHANNELS
    if not pcm or len(pcm) % frame_bytes:
        raise NarrationError("Gemini returned invalid narration audio. Nothing was rendered.")
    return len(pcm) / (PCM_SAMPLE_RATE * frame_bytes)


def _caption_token(value: str) -> str:
    return "".join(character for character in value.casefold() if character.isalnum() or character == "'")


def _is_contiguous_caption_phrase(caption_text: str, spoken_text: str) -> bool:
    caption_tokens = [_caption_token(token) for token in caption_text.split()]
    spoken_tokens = [_caption_token(token) for token in spoken_text.split()]
    caption_tokens = [token for token in caption_tokens if token]
    spoken_tokens = [token for token in spoken_tokens if token]
    if not 3 <= len(caption_tokens) <= 9 or len(caption_tokens) > len(spoken_tokens):
        return False
    return any(
        spoken_tokens[index : index + len(caption_tokens)] == caption_tokens
        for index in range(len(spoken_tokens) - len(caption_tokens) + 1)
    )


def write_pcm_wav(output_path: Path, pcm: bytes) -> float:
    """Atomically persist known-format Gemini TTS PCM; no external audio package is needed."""

    frame_bytes = PCM_SAMPLE_WIDTH * PCM_CHANNELS
    if not pcm or len(pcm) % frame_bytes:
        raise NarrationError("The returned narration audio is invalid. Nothing was rendered.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(f".{output_path.stem}.tmp{output_path.suffix}")
    try:
        with wave.open(str(temporary), "wb") as handle:
            handle.setnchannels(PCM_CHANNELS)
            handle.setsampwidth(PCM_SAMPLE_WIDTH)
            handle.setframerate(PCM_SAMPLE_RATE)
            handle.writeframes(pcm)
        temporary.replace(output_path)
    except OSError as error:
        raise NarrationError("The narration audio could not be saved safely. Nothing was rendered.") from error
    finally:
        temporary.unlink(missing_ok=True)
    return len(pcm) / (PCM_SAMPLE_RATE * frame_bytes)


def _write_subtitles(
    project_dir: Path,
    version: RevisionVersion,
    draft: NarrationDraft,
    *,
    narration_words: list[TranscriptWord] | None = None,
) -> Path:
    if draft.plan.beats:
        if not draft.artifacts.caption_path:
            raise NarrationError("The timed caption track is unavailable. Create a new voice draft before rendering.")
        path = project_dir / draft.artifacts.caption_path
        if path.is_file() and path.stat().st_size > 0:
            return path
        captions: list[TimedNarrationCaption] = []
        for beat in draft.plan.beats:
            duration = beat.actual_audio_duration_seconds
            if duration is None:
                raise NarrationError("The timed narration audio is unavailable. Create a new voice draft before rendering.")
            captions.append(
                TimedNarrationCaption(
                    start=beat.source_start - version.source_start,
                    end=beat.source_start - version.source_start + duration,
                    text=beat.caption_text,
                    emphasized_text=beat.emphasized_text,
                    placement=beat.placement,
                    mode=beat.caption_mode,
                    spoken_text=beat.spoken_text,
                    spoken_words=tuple(
                        word
                        for word in narration_words or []
                        if word.end > beat.source_start - version.source_start
                        and word.start < beat.source_start - version.source_start + duration
                    ),
                )
            )
        write_timed_narration_captions(captions, path)
        return path
    words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
    overlay = version.plan.overlay if version.plan is not None else None
    caption_policy = version.plan.caption_policy if version.plan is not None else (
        EditorialCaptionPolicy.SPOKEN_CAPTIONS if words else EditorialCaptionPolicy.NONE
    )
    path = project_dir / "editorial" / "subtitles" / f"{version.id}-narration.ass"
    write_ass_captions(
        words if caption_policy is EditorialCaptionPolicy.SPOKEN_CAPTIONS else [],
        version.source_start,
        version.source_end,
        path,
        overlay_text=overlay.text if overlay else None,
        overlay_start=overlay.start if overlay else None,
        overlay_end=overlay.end if overlay else None,
    )
    return path


def _candidate_for_version(project: ProjectState, version: RevisionVersion):
    candidate_id = version.id.split("-v", maxsplit=1)[0]
    for candidate in project.candidates:
        if candidate.id == candidate_id:
            return candidate.model_copy(update={"start": version.source_start, "end": version.source_end})
    raise NarrationError("The selected clip is no longer available.")


def _stored_version(ledger, candidate_id: str, version_id: str) -> RevisionVersion:  # type: ignore[no-untyped-def]
    for history in ledger.histories:
        if history.candidate_id == candidate_id:
            for version in history.versions:
                if version.id == version_id:
                    return version
    raise NarrationError("The narration record changed while the draft was running. Nothing was applied.")


def _next_draft_id(version: RevisionVersion) -> str:
    return f"narration-{len(version.narration_drafts) + 1}"


def _word_count(text: str) -> int:
    return len([part for part in text.split() if part])


def _max_words(version: RevisionVersion) -> int:
    return max(MIN_NARRATION_WORDS, min(120, int((version.source_end - version.source_start) * 2.1)))


def _min_flow_words(version: RevisionVersion) -> int:
    """Require enough narrated content to carry a visual sequence rather than end halfway through."""

    duration = version.source_end - version.source_start
    return max(MIN_NARRATION_WORDS, min(_max_words(version), math.ceil(duration * 1.4)))


def _append_warning(project: ProjectState, warning: str) -> None:
    if warning not in project.warnings:
        project.warnings.append(warning)


def _research_queries(interaction: object) -> list[str]:
    values: list[str] = []
    for step in _steps(interaction):
        if getattr(step, "type", None) != "google_search_call":
            continue
        arguments = getattr(step, "arguments", None)
        queries = getattr(arguments, "queries", None) if arguments is not None else None
        if isinstance(arguments, dict):
            queries = arguments.get("queries")
        if isinstance(queries, list):
            values.extend(query for query in queries if isinstance(query, str) and query.strip())
    return list(dict.fromkeys(values))


def _research_citations(interaction: object) -> list[ResearchCitation]:
    citations: list[ResearchCitation] = []
    seen: set[str] = set()
    for step in _steps(interaction):
        if getattr(step, "type", None) != "model_output":
            continue
        content = getattr(step, "content", None)
        for block in content if isinstance(content, list) else []:
            annotations = getattr(block, "annotations", None)
            for annotation in annotations if isinstance(annotations, list) else []:
                if getattr(annotation, "type", None) != "url_citation":
                    continue
                url = getattr(annotation, "url", None)
                title = getattr(annotation, "title", None)
                if isinstance(url, str) and isinstance(title, str) and url not in seen:
                    citations.append(ResearchCitation(title=title or url, url=url))
                    seen.add(url)
    return citations


def _steps(interaction: object) -> list[object]:
    steps = getattr(interaction, "steps", None)
    return list(steps) if isinstance(steps, (list, tuple)) else []


def _default_director(api_key: str, model_name: str) -> GeminiNarrationDirector:
    return GeminiFileNarrationDirector(api_key, model_name)


def _default_tts(api_key: str, model_name: str) -> GeminiTTSClient:
    return GeminiNaturalTTSClient(api_key, model_name)
