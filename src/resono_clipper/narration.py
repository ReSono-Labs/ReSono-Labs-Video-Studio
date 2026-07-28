"""Bounded natural-narration drafts: Gemini direction, Gemini TTS, and local rendering."""

from __future__ import annotations

import base64
from array import array
import math
from dataclasses import dataclass
import hashlib
import json
import logging
from pathlib import Path
import subprocess
import sys
import time
from typing import Callable, Protocol
import wave

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .captions import TimedNarrationCaption, write_ass_captions, write_timed_narration_captions
from .config import Settings
from .editorial import ContextSelection, EditorialError, EditorialLedgerService
from .frame_manifest import (
    FrameManifestError,
    ManifestWindow,
    ensure_source_frame_manifest,
    manifest_windows,
    save_visible_actions,
)
from .models import (
    CandidateRevisionHistory,
    NarrationBeat,
    EditorialAudioPolicy,
    EditorialBrief,
    EditorialCaptionPolicy,
    EditorialProjectStatus,
    NarrationArtifacts,
    NarrationAlignmentStatus,
    NarrationDeliveryStyle,
    NarrationDraft,
    NarrationPlan,
    NarrationRequest,
    NarrationSegmentKind,
    NarrationTimebase,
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
MAX_PLAN_SELF_CORRECTIONS = 2
MAX_TTS_REQUESTS_PER_SPEECH_SEGMENT = 1
MAX_NARRATION_TRANSCRIPT_EVIDENCE_LINES = 240
NARRATION_TRANSCRIPT_WINDOW_WORDS = 20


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

    def __init__(self, message: str, measurements: list[dict[str, object]] | None = None) -> None:
        super().__init__(message)
        self.measurements = measurements or []


@dataclass
class TTSRequestBudget:
    used: int = 0
    # ``None`` means the service derives a work-scaled allowance from the
    # current semantic plan. Tests and callers may still supply a smaller
    # explicit ceiling to prove safe budget rejection.
    maximum: int | None = None
    work_scaled: bool = True

    def __post_init__(self) -> None:
        if self.maximum is not None:
            self.work_scaled = False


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


class _VisualWindowAnalysis(BaseModel):
    """Strict local aggregation input returned for one independent image window."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    version_id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    window_id: str = Field(min_length=1, max_length=100)
    window_index: int = Field(ge=1)
    window_count: int = Field(ge=1)
    section_ids: list[str] = Field(min_length=1, max_length=8)
    visible_sequence_summary: str = Field(min_length=3, max_length=120)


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
    def tts_requests_per_speech_segment(self) -> int:
        return MAX_TTS_REQUESTS_PER_SPEECH_SEGMENT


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
            windows = manifest_windows(manifest)
            frame_by_section = {
                section.id: frame_path
                for section, frame_path in zip(manifest.sections, frame_paths, strict=True)
            }
            if len(windows) == 1:
                return self._create_plan_interaction(
                    client,
                    prompt,
                    windows[0],
                    frame_by_section,
                    use_current_research=use_current_research,
                )

            analyses: list[_VisualWindowAnalysis] = []
            usages: list[ProviderUsage] = []
            for window in windows:
                input_parts = [{"type": "text", "text": _visual_window_prompt(window)}]
                input_parts.extend(_inline_window_images(window, frame_by_section))
                interaction = client.interactions.create(
                    model=self._model_name,
                    input=input_parts,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": _VisualWindowAnalysis.model_json_schema(),
                    },
                    generation_config={"thinking_level": "high"},
                )
                raw_text = getattr(interaction, "output_text", None)
                if not isinstance(raw_text, str) or not raw_text.strip():
                    raise NarrationError("Gemini did not return a complete visual window analysis. Nothing was changed.")
                analysis = _VisualWindowAnalysis.model_validate_json(raw_text)
                _validate_visual_window_analysis(window, analysis)
                analyses.append(analysis)
                if (usage := _provider_usage(interaction)) is not None:
                    usages.append(usage)

            aggregation_prompt = prompt + "\n\n" + _visual_aggregation_prompt(manifest, analyses)
            options: dict[str, object] = {
                "model": self._model_name,
                "input": [{"type": "text", "text": aggregation_prompt}],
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
            plan = NarrationPlan.model_validate_json(raw_text)
            _require_candidate_relative_provider_timebase(plan)
            if (usage := _provider_usage(interaction)) is not None:
                usages.append(usage)
            return NarrationPlanResult(
                plan=plan,
                usage=_sum_provider_usage(usages),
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

    def _create_plan_interaction(
        self,
        client: object,
        prompt: str,
        window: ManifestWindow,
        frame_by_section: dict[str, Path],
        *,
        use_current_research: bool,
    ) -> NarrationPlanResult:
        input_parts = [{"type": "text", "text": prompt}]
        input_parts.extend(_inline_window_images(window, frame_by_section))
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
        plan = NarrationPlan.model_validate_json(raw_text)
        _require_candidate_relative_provider_timebase(plan)
        return NarrationPlanResult(
            plan=plan,
            usage=_provider_usage(interaction),
            citations=tuple(_research_citations(interaction)),
            research_queries=tuple(_research_queries(interaction)),
            interaction_id=_interaction_id(interaction),
        )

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
            _require_candidate_relative_provider_timebase(payload.plan)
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
                if isinstance(error, NarrationPacingGateError) and error.measurements:
                    rejected["timing_measurements"] = error.measurements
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
                        cancellation_requested=lambda: _narration_cancel_requested(
                            self._store,
                            project_id,
                        ),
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
            narration_words, alignment_status = self._generated_narration_words(
                audio_path,
                draft.plan,
            )
            draft = draft.model_copy(
                update={
                    "plan": draft.plan.model_copy(
                        update={
                            "beats": [
                                beat.model_copy(
                                    update={
                                        "alignment_status": (
                                            alignment_status
                                            if beat.kind is NarrationSegmentKind.SPEECH
                                            else NarrationAlignmentStatus.NOT_ATTEMPTED
                                        )
                                    }
                                )
                                for beat in draft.plan.beats
                            ]
                        }
                    )
                }
            )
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

    def _generated_narration_words(
        self,
        audio_path: Path,
        plan: NarrationPlan,
    ) -> tuple[list[TranscriptWord], NarrationAlignmentStatus]:
        """Accept word choreography only after exact local script validation."""

        try:
            result = self._narration_transcriber.transcribe(audio_path, self._settings.whisper_model)
        except (NoUsableSpeechError, TranscriptionError):
            # The clean beat headline remains a safe fallback. A provider or
            # local alignment problem cannot silently invent word timings.
            return [], NarrationAlignmentStatus.UNAVAILABLE
        words = [word for segment in result.segments for word in segment.words]
        if not words:
            return [], NarrationAlignmentStatus.UNAVAILABLE
        origin = plan.beats[0].source_start
        assigned_word_count = 0
        for beat in plan.beats:
            start = beat.source_start - origin
            end = beat.source_end - origin
            assigned = [
                word
                for word in words
                if start <= (word.start + word.end) / 2 < end
                or (
                    beat is plan.beats[-1]
                    and abs((word.start + word.end) / 2 - end) <= 0.001
                )
            ]
            assigned_word_count += len(assigned)
            if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE:
                if assigned:
                    return [], NarrationAlignmentStatus.UNAVAILABLE
                continue
            intended = [_caption_token(token) for token in beat.spoken_text.split()]
            observed = [_caption_token(word.text) for word in assigned]
            if intended != observed:
                return [], NarrationAlignmentStatus.UNAVAILABLE
        if assigned_word_count != len(words):
            return [], NarrationAlignmentStatus.UNAVAILABLE
        return words, NarrationAlignmentStatus.AVAILABLE_VALIDATED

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


def _inline_window_images(
    window: ManifestWindow,
    frame_by_section: dict[str, Path],
) -> list[dict[str, str]]:
    parts: list[dict[str, str]] = []
    for section in window.sections:
        frame_path = frame_by_section.get(section.id)
        if frame_path is None:
            raise NarrationError("The local source-frame map is incomplete. Create a new voice draft before continuing.")
        image_bytes = frame_path.read_bytes()
        if not image_bytes:
            raise NarrationError("A local source screenshot is unavailable. Create a new voice draft before continuing.")
        parts.append(
            {
                "type": "image",
                "data": base64.b64encode(image_bytes).decode("ascii"),
                "mime_type": "image/jpeg",
            }
        )
    return parts


def _visual_window_prompt(window: ManifestWindow) -> str:
    section_payload = [
        {
            "section_id": section.id,
            "source_start": section.source_start,
            "source_end": section.source_end,
            "candidate_start": section.candidate_start,
            "candidate_end": section.candidate_end,
            "sample_source_time": section.sample_source_time,
            "selection_reason": section.selection_reason.value,
        }
        for section in window.sections
    ]
    return "\n".join(
        [
            "Analyze only this bounded ordered source-frame window.",
            "Return only JSON matching the supplied schema. Describe the visible sequence factually in at most 120 characters.",
            "The first or last image may overlap an adjacent window. Do not infer actions outside this window.",
            "Copy every identity and ordered section ID exactly.",
            f"schema_version: 1",
            f"source_sha256: {window.source_sha256}",
            f"version_id: {window.version_id}",
            f"window_id: {window.id}",
            f"window_index: {window.index}",
            f"window_count: {window.count}",
            "sections: " + json.dumps(section_payload, ensure_ascii=False),
        ]
    )


def _validate_visual_window_analysis(window: ManifestWindow, analysis: _VisualWindowAnalysis) -> None:
    if (
        analysis.schema_version != 1
        or analysis.source_sha256 != window.source_sha256
        or analysis.version_id != window.version_id
        or analysis.window_id != window.id
        or analysis.window_index != window.index
        or analysis.window_count != window.count
        or tuple(analysis.section_ids) != window.section_ids
    ):
        raise NarrationError("Gemini returned a visual window that does not match the complete local manifest.")


def _visual_aggregation_prompt(
    manifest: SourceFrameManifest,
    analyses: list[_VisualWindowAnalysis],
) -> str:
    expected_windows = manifest_windows(manifest)
    if len(analyses) != len(expected_windows):
        raise NarrationError("The visual-window analysis is incomplete. Nothing was changed.")
    for window, analysis in zip(expected_windows, analyses, strict=True):
        _validate_visual_window_analysis(window, analysis)
    payload = [
        {
            "i": analysis.window_index,
            "t": [window.source_start, window.source_end],
            "s": analysis.section_ids,
            "v": analysis.visible_sequence_summary,
        }
        for window, analysis in zip(expected_windows, analyses, strict=True)
    ]
    return "\n".join(
        [
            "Complete locally validated visual evidence follows.",
            "These independent bounded windows are in exact source order. Adjacent windows deliberately repeat their overlap section.",
            "Their ordered union covers the complete selected interval. Use every window, deduplicate only the repeated overlap, and do not rely on remote conversation memory.",
            "Compact keys: i=validated window index, t=absolute source range, s=ordered section IDs, v=visible sequence.",
            "Visual window analyses: " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        ]
    )


def _sum_provider_usage(usages: list[ProviderUsage]) -> ProviderUsage | None:
    if not usages:
        return None

    def summed(field: str) -> int | None:
        values = [getattr(usage, field) for usage in usages]
        return sum(value for value in values if value is not None) if any(value is not None for value in values) else None

    return ProviderUsage(
        input_tokens=summed("input_tokens"),
        output_tokens=summed("output_tokens"),
        total_tokens=summed("total_tokens"),
    )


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
    transcript_lines, transcript_compacted = _bounded_narration_transcript_lines(relevant_words)
    safe_notes = [
        {"intent": note.intent.value, "source_time": round(note.source_time, 2), "text": note.text.strip()}
        for note in history.notes
        if note.version_id == version.id
    ]
    return "\n".join(
        [
            "You are a meticulous short-video creative director. Analyze only the ordered uploaded source screenshots and supplied local brief. The images are a compact sequence from one bounded short, not unrelated examples.",
            "Return only JSON matching the response schema. Do not include analysis, hidden reasoning, markdown, code, a transcript, or extra text.",
            "Read the ordered frame manifest before writing. Build an end-to-end edit for the user's stated outcome that follows the visible action in order: open on what first appears, move with each labeled section, and close on the final visible state. Do not describe an action before its source frame/time or keep speaking after the visible sequence has ended.",
            "Write one natural narration that makes this exact clip understandable to its stated audience. Open quickly, explain only visible/source-supported value, and end with the supplied CTA only when it is supported by the brief.",
            "Every factual product claim must be visibly supported by the uploaded clip or explicitly listed in approved_claims. Do not promise results, views, savings, speed, integrations, or capabilities that are not supported.",
            "This narration is a new voiceover layer. Never pretend it is a transcript or words spoken in the source.",
            "The narration length must follow the visible story and the user's requested outcome. Do not target a preset final duration, preset total word count, or preset number of intervals.",
            "Set schema_version=3 and timebase='candidate_relative'. Return a variable-length ordered beats array representing the complete semantic timeline from exactly 0.0 through the clip duration. Every interval must be contiguous with the next: no overlap and no uncovered time, however small.",
            "For each interval set kind='speech' or kind='intentional_silence'. A speech interval is one coherent Gemini voice work unit, lasts no more than 30 seconds, has nonempty spoken_text, silence_reason='', and includes ordered section_ids plus a concise visible_action supported by those sections. An intentional_silence interval has spoken_text='', a nonempty silence_reason explaining why the visible action benefits from quiet, caption_mode='none', caption_text='', emphasized_text='', and the same visual evidence fields. Never use implicit gaps for pauses.",
            "Set script to the exact speech-interval spoken_text values joined by one space in timeline order. Write each speech unit to fit its declared visual interval at natural conversational pace; local code measures the returned PCM and rejects an overrun instead of stretching the source video.",
            "For a speech interval choose one caption treatment only when it improves attention or understanding: caption_mode='none' with empty text; 'phrase' for one exact contiguous 3–9-word spoken phrase; 'word_sequence' only when word choreography is genuinely valuable; or 'hold_to_beat_end'. Nonempty caption_text must be 72 characters or fewer, emphasized_text must be one exact word inside it, and placement must be top or bottom to avoid visible UI. Local code uses word_sequence only after local ASR validates the generated words; otherwise it truthfully falls back to phrase timing.",
            f"Use this exact built-in voice: {request.voice.value}. Make delivery_instruction specific to pacing, tone, and emphasis, but do not request voice imitation.",
            "Every evidence item must use absolute source seconds inside the clip and supports='narration'. Local code rebuilds this evidence from the validated semantic intervals before persistence.",
            "Current-web research enabled: " + ("yes; use it only for audience/platform style, cite no product facts from it" if use_current_research else "no; do not assume current trends"),
            "Source hash: " + project.source.sha256,
            f"Candidate/version: {version.id}",
            f"Clip source range: {version.source_start:.2f}s–{version.source_end:.2f}s",
            _narration_manifest_prompt_line(manifest),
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
            (
                "Relevant local words"
                + (" (deterministic ordered windows spanning the complete clip)" if transcript_compacted else "")
                + ": "
            )
            + (
                " ".join(transcript_lines)
                if transcript_lines
                else "No usable local speech exists. Use the visible clip only."
            ),
        ]
    )


def _bounded_narration_transcript_lines(
    words: list[TranscriptWord],
) -> tuple[list[str], bool]:
    """Bound prompt size while retaining verbatim windows across the full interval."""

    if len(words) <= MAX_NARRATION_TRANSCRIPT_EVIDENCE_LINES:
        selected = words
        compacted = False
    else:
        window_count = max(
            2,
            MAX_NARRATION_TRANSCRIPT_EVIDENCE_LINES // NARRATION_TRANSCRIPT_WINDOW_WORDS,
        )
        max_start = max(0, len(words) - NARRATION_TRANSCRIPT_WINDOW_WORDS)
        starts = {
            round(index * max_start / (window_count - 1))
            for index in range(window_count)
        }
        indices = sorted(
            {
                word_index
                for start in starts
                for word_index in range(
                    start,
                    min(start + NARRATION_TRANSCRIPT_WINDOW_WORDS, len(words)),
                )
            }
        )
        selected = [words[index] for index in indices]
        compacted = True
    return (
        [f"[{word.start:.2f}-{word.end:.2f}] {word.text.strip()}" for word in selected],
        compacted,
    )


def _narration_manifest_prompt_line(manifest: SourceFrameManifest) -> str:
    if len(manifest.sections) <= 8:
        return "Frame manifest (the uploaded images appear in this exact order): " + json.dumps(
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
        )
    return "Complete frame manifest identity (bounded visual-window analyses will follow): " + json.dumps(
        {
            "schema_version": manifest.schema_version,
            "version_id": manifest.version_id,
            "source_sha256": manifest.source_sha256,
            "source_start": manifest.source_start,
            "source_end": manifest.source_end,
            "section_count": len(manifest.sections),
            "window_count": len(manifest_windows(manifest)),
        },
        ensure_ascii=False,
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
        raise NarrationError("Gemini did not return the required semantic timeline. Nothing was rendered. Try again.")
    expected_script = " ".join(
        beat.spoken_text
        for beat in plan.beats
        if beat.kind is NarrationSegmentKind.SPEECH
    )
    if plan.script != expected_script:
        raise NarrationError(
            "Gemini's script does not exactly match its ordered speech intervals. "
            "Nothing was rendered. Try again."
        )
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


def _require_candidate_relative_provider_timebase(plan: NarrationPlan) -> None:
    """Reject a new provider plan unless it declares the one wire timebase."""

    if plan.schema_version != 3 or plan.timebase is not NarrationTimebase.CANDIDATE_RELATIVE:
        raise NarrationError(
            "Gemini returned narration timing without the required versioned candidate-relative timebase. "
            "Nothing was changed. Try again."
        )


def _canonicalize_timed_evidence(plan: NarrationPlan, version: RevisionVersion) -> NarrationPlan:
    """Convert only an explicitly candidate-relative plan to source coordinates."""

    if not plan.beats:
        return plan
    if plan.timebase is NarrationTimebase.CANDIDATE_RELATIVE:
        duration = version.source_end - version.source_start
        if any(
            beat.source_start < 0
            or beat.source_start >= beat.source_end
            or beat.source_end > duration + 0.001
            for beat in plan.beats
        ):
            raise NarrationError(
                "Gemini returned candidate-relative narration timing outside this clip. "
                "Nothing was changed. Try again."
            )
        beats = [
            beat.model_copy(
                update={
                    "source_start": round(beat.source_start + version.source_start, 3),
                    "source_end": round(beat.source_end + version.source_start, 3),
                }
            )
            for beat in plan.beats
        ]
    elif plan.timebase is NarrationTimebase.SOURCE_ABSOLUTE:
        # Backward-read path for persisted pre-correction records and fixtures.
        # No numeric-range inference or mutation is performed.
        beats = list(plan.beats)
    else:  # pragma: no cover - Enum validation rejects this before the service.
        raise NarrationError("The narration timing coordinate system is unsupported.")
    evidence = [
        RevisionEvidence(
            kind=RevisionEvidenceKind.VISUAL,
            start=beat.source_start,
            end=beat.source_end,
            supports=RevisionEvidenceSupport.NARRATION,
        )
        for beat in beats
    ]
    return plan.model_copy(
        update={
            "timebase": NarrationTimebase.SOURCE_ABSOLUTE,
            "beats": beats,
            "evidence": evidence,
        }
    )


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
        "kind",
        "spoken_text",
        "silence_reason",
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
        "kind": {"type": "string", "enum": ["speech", "intentional_silence"]},
        "spoken_text": {"type": "string"},
        "silence_reason": {"type": "string"},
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
            "schema_version": {"type": "integer", "enum": [3]},
            "timebase": {"type": "string", "enum": ["candidate_relative"]},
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
        "required": ["schema_version", "timebase", "script", "delivery_instruction", "voice", "rationale", "evidence", "beats"],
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
            "schema_version": 2,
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
    """Require an explicit semantic interval for every instant in the candidate."""

    ordered = sorted(beats, key=lambda beat: beat.source_start)
    if ordered != beats:
        raise NarrationError("Gemini returned semantic intervals out of order. Nothing was rendered. Try again.")
    if abs(beats[0].source_start - version.source_start) > 0.01:
        raise NarrationError("Gemini left the opening outside its semantic timeline. Nothing was rendered. Try again.")
    prior_end = version.source_start
    for beat in beats:
        if beat.source_start < version.source_start or beat.source_end > version.source_end:
            raise NarrationError("Gemini timed a semantic interval outside this clip. Nothing was rendered.")
        if beat.source_start < prior_end - 0.01:
            raise NarrationError("Gemini overlapped semantic intervals. Nothing was rendered. Try again.")
        if abs(beat.source_start - prior_end) > 0.01:
            raise NarrationError("Gemini left an uncovered interval. Nothing was rendered. Try again.")
        if (
            beat.kind is NarrationSegmentKind.SPEECH
            and beat.source_end - beat.source_start > 30.0 + 0.01
        ):
            raise NarrationError(
                "Gemini made one speech interval larger than the bounded voice work unit. "
                "Nothing was rendered. Try again."
            )
        if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE and not beat.visible_action:
            raise NarrationError(
                "Gemini did not visibly justify an intentional-silence interval. "
                "Nothing was rendered. Try again."
            )
        if _word_count(beat.caption_text) > 9:
            raise NarrationError("Gemini made a caption too dense to read. Nothing was rendered. Try again.")
        if (
            beat.kind is NarrationSegmentKind.SPEECH
            and beat.caption_text
            and not _is_contiguous_caption_phrase(beat.caption_text, beat.spoken_text)
        ):
            raise NarrationError("Gemini wrote caption text that is not an exact spoken phrase. Nothing was rendered. Try again.")
        prior_end = beat.source_end
    if abs(prior_end - version.source_end) > 0.01:
        raise NarrationError("Gemini left the closing outside its semantic timeline. Nothing was rendered. Try again.")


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
    # Semantic intervals may group multiple neighboring source-manifest
    # sections. They cannot reorder the durable visual evidence.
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
    cancellation_requested: Callable[[], bool] | None = None,
) -> tuple[NarrationPlan, bytes, list[TTSResult]]:
    """Synthesize only speech work units and compose the complete local timeline."""

    cache = cache if cache is not None else {}
    budget = budget if budget is not None else TTSRequestBudget()
    speech_count = sum(
        beat.kind is NarrationSegmentKind.SPEECH
        for beat in plan.beats
    )
    if budget.work_scaled:
        budget.maximum = budget.used + speech_count * MAX_TTS_REQUESTS_PER_SPEECH_SEGMENT
    rendered_beats: list[NarrationBeat] = []
    results: list[TTSResult] = []
    for beat in plan.beats:
        if cancellation_requested is not None and cancellation_requested():
            raise NarrationError(
                "The local narration operation was cancelled. Retry to continue from saved work."
            )
        if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE:
            rendered_beats.append(
                beat.model_copy(
                    update={
                        "scheduled_start_seconds": round(
                            beat.source_start - version.source_start,
                            6,
                        ),
                        "scheduled_end_seconds": round(
                            beat.source_end - version.source_start,
                            6,
                        ),
                        "alignment_status": NarrationAlignmentStatus.NOT_ATTEMPTED,
                    }
                )
            )
            continue
        slot_seconds = beat.source_end - beat.source_start
        target_seconds = max(0.1, slot_seconds - 0.15)
        delivery = (
            plan.delivery_instruction
            + f" Deliver this clearly and efficiently within its {target_seconds:.1f}-second screen moment. Use normal conversational pacing with no intro, outro, artificial pauses, rushed delivery, or trailing silence."
        )
        cache_key = (beat.spoken_text, plan.voice.value, delivery)
        result = cache.get(cache_key)
        if result is None:
            if budget.maximum is None or budget.used >= budget.maximum:
                raise NarrationPacingGateError(
                    f"This draft reached its visible limit of {budget.maximum} Gemini voice requests. "
                    "Nothing else was requested or rendered. Review the saved correction lesson and try again.",
                    [_beat_timing_measurement(item) for item in rendered_beats],
                )
            result = tts.synthesize(beat.spoken_text, delivery, plan.voice)
            budget.used += 1
            cache[cache_key] = result
        result = _recover_timed_tts(tts, plan, beat, target_seconds, result)
        duration = _pcm_duration(result.pcm)
        measured_beat = _with_audio_measurements(version, beat, result.pcm)
        if measured_beat.audible_start_seconds is None:
            raise NarrationPacingGateError(
                "Gemini returned a voice segment with no audible samples. Nothing was rendered. Try again.",
                [
                    *[_beat_timing_measurement(item) for item in rendered_beats],
                    _beat_timing_measurement(measured_beat),
                ],
            )
        if duration > slot_seconds:
            raise NarrationPacingGateError(
                f"Gemini narration ran {duration:.1f} seconds for a {slot_seconds:.1f}-second visible screen moment. Nothing was rendered. Try again.",
                [
                    *[_beat_timing_measurement(item) for item in rendered_beats],
                    _beat_timing_measurement(measured_beat),
                ],
            )
        rendered_beats.append(measured_beat)
        results.append(result)
    _validate_actual_audio_flow(version, rendered_beats)
    return plan.model_copy(update={"beats": rendered_beats}), _compose_timed_pcm(version, rendered_beats, results), results


def _narration_cancel_requested(store: ProjectStore, project_id: str) -> bool:
    project = store.load(project_id)
    return bool(
        project.active_operation is not None
        and project.active_operation.cancel_requested
    )


def _recover_timed_tts(
    tts: GeminiTTSClient,
    plan: NarrationPlan,
    beat: NarrationBeat,
    target_seconds: float,
    initial: TTSResult,
) -> TTSResult:
    """Validate and retain the exact Gemini PCM; never time-stretch the voice."""

    _pcm_duration(initial.pcm)
    return initial


def _validate_actual_audio_flow(version: RevisionVersion, beats: list[NarrationBeat]) -> None:
    """Ensure speech has measured audio and explicit silence never claims it."""

    measurements = [_beat_timing_measurement(beat) for beat in beats]
    for beat in beats:
        if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE:
            if beat.actual_audio_duration_seconds is not None:
                raise NarrationPacingGateError(
                    "An intentional-silence interval unexpectedly contains generated voice audio.",
                    measurements,
                )
            continue
        duration = beat.actual_audio_duration_seconds
        if duration is None:
            raise NarrationPacingGateError(
                "The returned narration timing was unavailable. Nothing was rendered.",
                measurements,
            )
        if duration > beat.source_end - beat.source_start + 0.001:
            raise NarrationPacingGateError(
                "The returned narration exceeds its semantic speech interval. Nothing was rendered. Try again.",
                measurements,
            )


def _compose_timed_pcm(version: RevisionVersion, beats: list[NarrationBeat], results: list[TTSResult]) -> bytes:
    frame_bytes = PCM_SAMPLE_WIDTH * PCM_CHANNELS
    total_frames = math.ceil((version.source_end - version.source_start) * PCM_SAMPLE_RATE)
    composed = bytearray(total_frames * frame_bytes)
    result_iterator = iter(results)
    for beat in beats:
        if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE:
            continue
        try:
            result = next(result_iterator)
        except StopIteration as error:  # pragma: no cover - protected by the synthesizer
            raise NarrationPacingGateError(
                "A generated speech work unit is missing. Nothing was rendered."
            ) from error
        offset_frames = round((beat.source_start - version.source_start) * PCM_SAMPLE_RATE)
        start = offset_frames * frame_bytes
        end = start + len(result.pcm)
        if end > len(composed):
            raise NarrationPacingGateError("The returned narration exceeds this clip. Nothing was rendered.")
        composed[start:end] = result.pcm
    try:
        next(result_iterator)
    except StopIteration:
        pass
    else:  # pragma: no cover - protected by the synthesizer
        raise NarrationPacingGateError(
            "Unexpected generated speech audio was returned. Nothing was rendered."
        )
    return bytes(composed)


def _pcm_duration(pcm: bytes) -> float:
    frame_bytes = PCM_SAMPLE_WIDTH * PCM_CHANNELS
    if not pcm or len(pcm) % frame_bytes:
        raise NarrationError("Gemini returned invalid narration audio. Nothing was rendered.")
    return len(pcm) / (PCM_SAMPLE_RATE * frame_bytes)


def _pcm_audible_bounds(pcm: bytes) -> tuple[float | None, float | None]:
    """Measure non-zero sample bounds without changing Gemini's returned PCM."""

    _pcm_duration(pcm)
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    first = next((index for index, sample in enumerate(samples) if sample != 0), None)
    if first is None:
        return None, None
    last = next(
        index
        for index in range(len(samples) - 1, first - 1, -1)
        if samples[index] != 0
    )
    return first / PCM_SAMPLE_RATE, (last + 1) / PCM_SAMPLE_RATE


def _with_audio_measurements(
    version: RevisionVersion,
    beat: NarrationBeat,
    pcm: bytes,
) -> NarrationBeat:
    duration = _pcm_duration(pcm)
    audible_start, audible_end = _pcm_audible_bounds(pcm)
    scheduled_start = beat.source_start - version.source_start
    return beat.model_copy(
        update={
            "actual_audio_duration_seconds": round(duration, 3),
            "pcm_duration_seconds": round(duration, 6),
            "audible_start_seconds": (
                round(audible_start, 6) if audible_start is not None else None
            ),
            "audible_end_seconds": (
                round(audible_end, 6) if audible_end is not None else None
            ),
            "scheduled_start_seconds": round(scheduled_start, 6),
            "scheduled_end_seconds": round(scheduled_start + duration, 6),
        }
    )


def _beat_timing_measurement(beat: NarrationBeat) -> dict[str, object]:
    """Return the sanitized reproducibility fields saved with a timing failure."""

    return {
        "source_start": beat.source_start,
        "source_end": beat.source_end,
        "pcm_duration_seconds": beat.pcm_duration_seconds,
        "audible_start_seconds": beat.audible_start_seconds,
        "audible_end_seconds": beat.audible_end_seconds,
        "scheduled_start_seconds": beat.scheduled_start_seconds,
        "scheduled_end_seconds": beat.scheduled_end_seconds,
        "alignment_status": beat.alignment_status.value,
    }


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
            if beat.kind is NarrationSegmentKind.INTENTIONAL_SILENCE:
                continue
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
                        for word in (
                            narration_words
                            if beat.alignment_status is NarrationAlignmentStatus.AVAILABLE_VALIDATED
                            else []
                        )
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
