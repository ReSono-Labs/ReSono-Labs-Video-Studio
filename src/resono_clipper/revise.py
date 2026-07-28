"""Bounded Gemini editorial planning and local versioned preview rendering."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import subprocess
import time
from typing import Callable, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .captions import write_ass_captions
from .config import Settings
from .editorial import (
    MAX_CONTEXT_WINDOW_SECONDS,
    ContextWindow,
    ContextSelection,
    EditorialError,
    EditorialLedgerService,
    context_windows,
)
from .models import (
    CandidateRevisionHistory,
    ClipCandidate,
    EditorialAction,
    EditorialAudioPolicy,
    EditorialCaptionPolicy,
    EditorialBrief,
    EditorialNote,
    EditorialNoteIntent,
    EditorialProjectStatus,
    EditorialRevisionPlan,
    GeminiEditorialResponse,
    ProjectState,
    ProjectStatus,
    ProviderUsage,
    RevisionArtifacts,
    RevisionEvidenceSupport,
    RevisionVersion,
    Stage,
    TranscriptWord,
)
from .media import scaled_media_work_timeout
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore
from .reframe import analyze_framing
from .render import (
    FFmpegFullRenderer,
    FFmpegPreviewRenderer,
    FramingAnalyzer,
    PreviewRenderer,
    RenderError,
    render_log_path,
)
from .select import REMOTE_DELETE_RETRY_SECONDS, REMOTE_POLL_SECONDS, REMOTE_PROCESSING_TIMEOUT_SECONDS, _gemini_api_key, _remote_state_name
from .transcribe import TranscriptionError, load_transcript


CONTEXT_PROXY_SECONDS_PER_MEDIA_SECOND = 4.0
MIN_CONTEXT_PROXY_TIMEOUT_SECONDS = 120
CONTEXT_TOLERANCE_SECONDS = 0.05
MAX_EDITORIAL_TRANSCRIPT_LINES_PER_WINDOW = 400
EDITORIAL_TRANSCRIPT_WINDOW_WORDS = 20
Runner = Callable[..., subprocess.CompletedProcess[str]]
Sleeper = Callable[[float], None]
Clock = Callable[[], float]


class EditorialResolutionError(RuntimeError):
    """A safe message for a failed or invalid Phase 2 resolution."""


class GeminiEditorialError(EditorialResolutionError):
    """An editorial failure which may include a remote-file cleanup warning."""

    def __init__(self, message: str, deletion_warning: str | None = None) -> None:
        super().__init__(message)
        self.deletion_warning = deletion_warning


@dataclass(frozen=True)
class EditorialPlanResult:
    response: GeminiEditorialResponse
    usage: ProviderUsage | None = None
    deletion_warning: str | None = None


@dataclass(frozen=True)
class EditorialUploadDisclosure:
    candidate_id: str
    version_id: str
    context_kind: str
    source_start: float
    source_end: float
    note_count: int
    window_count: int
    max_window_seconds: float
    windows: tuple[ContextWindow, ...]

    @property
    def duration_seconds(self) -> float:
        return self.source_end - self.source_start


@dataclass(frozen=True)
class EditorialContextWindowRequest:
    """One locally identified video proxy request; never durable remote state."""

    window: ContextWindow
    proxy_path: Path
    source_sha256: str
    version_id: str
    transcript_evidence: tuple[str, ...] = ()
    transcript_compacted: bool = False


class _EditorialWindowEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    visible_evidence: str = Field(min_length=3, max_length=300)


class _EditorialWindowAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    version_id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    window_id: str = Field(min_length=1, max_length=100)
    window_index: int = Field(ge=1)
    window_count: int = Field(ge=1)
    visible_sequence_summary: str = Field(min_length=3, max_length=500)
    evidence: list[_EditorialWindowEvidence] = Field(default_factory=list, max_length=12)


class GeminiEditorialClient(Protocol):
    """Small remote test seam; Gemini sees ordered videos and returns strict JSON."""

    def analyze(
        self,
        proxy_path: Path,
        prompt: str,
        response_schema: dict[str, object],
    ) -> EditorialPlanResult:
        """Analyze one bounded proxy and delete its remote file."""

    def analyze_windowed(
        self,
        requests: list[EditorialContextWindowRequest],
        prompt: str,
        response_schema: dict[str, object],
    ) -> EditorialPlanResult:
        """Analyze each bounded video independently, then aggregate locally."""


class GeminiFileEditorialClient:
    """Gemini Files + Interactions client with immediate remote-file cleanup."""

    def __init__(
        self,
        api_key: str,
        model_name: str,
        client_factory: Callable[..., object] | None = None,
        sleeper: Sleeper = time.sleep,
        clock: Clock = time.monotonic,
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client_factory = client_factory
        self._sleeper = sleeper
        self._clock = clock

    def analyze(
        self,
        proxy_path: Path,
        prompt: str,
        response_schema: dict[str, object],
    ) -> EditorialPlanResult:
        client = self._create_client()
        if not isinstance(proxy_path, Path):
            raise EditorialResolutionError("The bounded editorial context is unavailable. Nothing was changed.")
        proxy_paths = (proxy_path,)
        remote_files: list[object] = []
        result: EditorialPlanResult | None = None
        failure: EditorialResolutionError | None = None
        try:
            for path in proxy_paths:
                remote_file = client.files.upload(file=path)
                remote_files.append(remote_file)
                remote_files[-1] = self._wait_until_active(client, remote_file)
            interaction = client.interactions.create(
                model=self._model_name,
                input=[
                    *[
                        {
                            "type": "video",
                            "uri": str(getattr(remote_file, "uri")),
                            "mime_type": str(getattr(remote_file, "mime_type")),
                        }
                        for remote_file in remote_files
                    ],
                    {"type": "text", "text": prompt},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": response_schema,
                },
            )
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise EditorialResolutionError("Gemini did not return a usable edit plan. Try again.")
            result = EditorialPlanResult(
                response=GeminiEditorialResponse.model_validate_json(raw_text),
                usage=_provider_usage(interaction),
            )
        except EditorialResolutionError as error:
            failure = error
        except ValidationError as error:
            failure = EditorialResolutionError(
                "Gemini returned an invalid edit plan ("
                + _validation_summary(error)
                + "). Nothing was changed. Try again."
            )
        except Exception:
            failure = EditorialResolutionError("Gemini could not review this clip. Nothing was changed. Try again.")

        deletion_warnings = [
            warning
            for remote_file in remote_files
            if (warning := self._delete_remote_file(client, remote_file)) is not None
        ]
        deletion_warning = " ".join(dict.fromkeys(deletion_warnings)) or None
        if failure is not None:
            raise GeminiEditorialError(str(failure), deletion_warning=deletion_warning) from failure
        if result is None:
            raise GeminiEditorialError("Gemini could not review this clip. Nothing was changed. Try again.", deletion_warning)
        return EditorialPlanResult(response=result.response, usage=result.usage, deletion_warning=deletion_warning)

    def analyze_windowed(
        self,
        requests: list[EditorialContextWindowRequest],
        prompt: str,
        response_schema: dict[str, object],
    ) -> EditorialPlanResult:
        if not requests:
            raise EditorialResolutionError("The bounded editorial context is unavailable. Nothing was changed.")
        client = self._create_client()
        analyses: list[_EditorialWindowAnalysis] = []
        usages: list[ProviderUsage] = []
        deletion_warnings: list[str] = []
        try:
            for request in requests:
                remote_file: object | None = None
                try:
                    remote_file = client.files.upload(file=request.proxy_path)
                    remote_file = self._wait_until_active(client, remote_file)
                    interaction = client.interactions.create(
                        model=self._model_name,
                        input=[
                            {
                                "type": "video",
                                "uri": str(getattr(remote_file, "uri")),
                                "mime_type": str(getattr(remote_file, "mime_type")),
                            },
                            {"type": "text", "text": _editorial_window_prompt(request, prompt)},
                        ],
                        response_format={
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": _editorial_window_response_schema(request),
                        },
                    )
                    raw_text = getattr(interaction, "output_text", None)
                    if not isinstance(raw_text, str) or not raw_text.strip():
                        raise EditorialResolutionError(
                            "Gemini did not return a complete editorial context window. Nothing was changed."
                        )
                    analysis = _EditorialWindowAnalysis.model_validate_json(raw_text)
                    _validate_editorial_window_analysis(request, analysis)
                    analyses.append(analysis)
                    if (usage := _provider_usage(interaction)) is not None:
                        usages.append(usage)
                finally:
                    if remote_file is not None:
                        if (warning := self._delete_remote_file(client, remote_file)) is not None:
                            deletion_warnings.append(warning)

            interaction = client.interactions.create(
                model=self._model_name,
                input=[
                    {
                        "type": "text",
                        "text": prompt + "\n\n" + _editorial_aggregation_prompt(requests, analyses),
                    }
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": response_schema,
                },
            )
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise EditorialResolutionError("Gemini did not return a usable edit plan. Try again.")
            response = GeminiEditorialResponse.model_validate_json(raw_text)
            if (usage := _provider_usage(interaction)) is not None:
                usages.append(usage)
            return EditorialPlanResult(
                response=response,
                usage=_sum_editorial_usage(usages),
                deletion_warning=" ".join(dict.fromkeys(deletion_warnings)) or None,
            )
        except EditorialResolutionError as error:
            raise GeminiEditorialError(
                str(error),
                deletion_warning=" ".join(dict.fromkeys(deletion_warnings)) or None,
            ) from error
        except ValidationError as error:
            raise GeminiEditorialError(
                "Gemini returned invalid bounded editorial evidence ("
                + _validation_summary(error)
                + "). Nothing was changed.",
                deletion_warning=" ".join(dict.fromkeys(deletion_warnings)) or None,
            ) from error
        except Exception as error:
            raise GeminiEditorialError(
                "Gemini could not review this clip. Nothing was changed. Try again.",
                deletion_warning=" ".join(dict.fromkeys(deletion_warnings)) or None,
            ) from error

    def _create_client(self) -> object:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise EditorialResolutionError("The Gemini client package is unavailable. Re-run run.sh and try again.") from error
            factory = genai.Client
        try:
            return factory(api_key=self._api_key)
        except Exception as error:
            raise EditorialResolutionError("Gemini could not be prepared. Try again.") from error

    def _wait_until_active(self, client: object, remote_file: object) -> object:
        remote_name = getattr(remote_file, "name", None)
        if not isinstance(remote_name, str) or not remote_name:
            raise EditorialResolutionError("Gemini did not return a valid uploaded clip. Try again.")
        deadline = self._clock() + REMOTE_PROCESSING_TIMEOUT_SECONDS
        current_file = remote_file
        while True:
            state = _remote_state_name(current_file)
            if state == "ACTIVE":
                return current_file
            if state == "FAILED":
                raise EditorialResolutionError("Gemini could not process the clip you approved for review. Try again.")
            if self._clock() >= deadline:
                raise EditorialResolutionError("Gemini video processing timed out. Try again.")
            self._sleeper(REMOTE_POLL_SECONDS)
            try:
                current_file = client.files.get(name=remote_name)
            except Exception as error:
                raise EditorialResolutionError("Gemini video processing could not be checked. Try again.") from error

    def _delete_remote_file(self, client: object, remote_file: object) -> str | None:
        remote_name = getattr(remote_file, "name", None)
        if not isinstance(remote_name, str) or not remote_name:
            return "The temporary Gemini review file could not be identified for deletion."
        for attempt in range(2):
            try:
                client.files.delete(name=remote_name)
                return None
            except Exception:
                if attempt == 0:
                    self._sleeper(REMOTE_DELETE_RETRY_SECONDS)
        return "Gemini completed the review, but deletion of its temporary remote file could not be confirmed."


def _editorial_window_prompt(request: EditorialContextWindowRequest, final_prompt: str) -> str:
    window = request.window
    return "\n".join(
        [
            "This is an independent bounded evidence pass for a later local editorial aggregation.",
            "Analyze only the uploaded window. Do not make the final edit decision yet.",
            "Return only JSON matching the supplied window-analysis schema and copy every identity exactly.",
            f"schema_version: 1",
            f"source_sha256: {request.source_sha256}",
            f"version_id: {request.version_id}",
            f"window_id: {window.id}",
            f"window_index: {window.index}",
            f"window_count: {window.count}",
            f"window_source_range: {window.source_start:.6f}-{window.source_end:.6f}",
            "Every evidence range must be finite, ordered, and inside this exact window.",
            (
                "Verbatim local transcript evidence"
                + (" (deterministic ordered samples spanning this window)" if request.transcript_compacted else "")
                + ": "
                + (" ".join(request.transcript_evidence) if request.transcript_evidence else "none")
            ),
            "The following final-planning context is supplied only to determine what visible evidence is relevant:",
            final_prompt,
        ]
    )


def _validate_editorial_window_analysis(
    request: EditorialContextWindowRequest,
    analysis: _EditorialWindowAnalysis,
) -> None:
    window = request.window
    if (
        analysis.schema_version != 1
        or analysis.source_sha256 != request.source_sha256
        or analysis.version_id != request.version_id
        or analysis.window_id != window.id
        or analysis.window_index != window.index
        or analysis.window_count != window.count
        or any(
            not math.isfinite(evidence.source_start)
            or not math.isfinite(evidence.source_end)
            or evidence.source_start < window.source_start - CONTEXT_TOLERANCE_SECONDS
            or evidence.source_end > window.source_end + CONTEXT_TOLERANCE_SECONDS
            or evidence.source_start >= evidence.source_end
            for evidence in analysis.evidence
        )
    ):
        raise EditorialResolutionError(
            "Gemini returned an editorial window that does not match the complete local context."
        )


def _editorial_aggregation_prompt(
    requests: list[EditorialContextWindowRequest],
    analyses: list[_EditorialWindowAnalysis],
) -> str:
    if len(requests) != len(analyses):
        raise EditorialResolutionError("The editorial context-window analysis is incomplete. Nothing was changed.")
    for request, analysis in zip(requests, analyses, strict=True):
        _validate_editorial_window_analysis(request, analysis)
    return "\n".join(
        [
            "Complete locally validated editorial evidence follows.",
            "The independent windows are in exact source order; their ordered union covers the complete selected context.",
            "Adjacent windows deliberately repeat five seconds. Deduplicate overlap evidence, use every window, and do not rely on remote conversation memory.",
            "Return the final strict editorial response now.",
            "Window analyses: "
            + json.dumps(
                [
                    {
                        "window_id": analysis.window_id,
                        "window_index": analysis.window_index,
                        "window_count": analysis.window_count,
                        "source_start": request.window.source_start,
                        "source_end": request.window.source_end,
                        "visible_sequence_summary": analysis.visible_sequence_summary,
                        "evidence": [item.model_dump(mode="json") for item in analysis.evidence],
                    }
                    for request, analysis in zip(requests, analyses, strict=True)
                ],
                ensure_ascii=False,
            ),
        ]
    )


def _sum_editorial_usage(usages: list[ProviderUsage]) -> ProviderUsage | None:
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


def editorial_proxy_path(
    project_dir: Path,
    version_id: str,
    *,
    window_index: int | None = None,
    window_count: int | None = None,
) -> Path:
    if window_index is None and window_count is None:
        name = f"{version_id}-context.mp4"
    elif window_index is not None and window_count is not None and 1 <= window_index <= window_count:
        name = f"{version_id}-context-window-{window_index:04d}-of-{window_count:04d}.mp4"
    else:
        raise EditorialResolutionError("The editorial context window identity is invalid.")
    return project_dir / "editorial" / "proxies" / name


def editorial_proxy_paths(project_dir: Path, version_id: str, context: ContextSelection) -> tuple[Path, ...]:
    windows = context_windows(context)
    if len(windows) == 1:
        return (editorial_proxy_path(project_dir, version_id),)
    return tuple(
        editorial_proxy_path(
            project_dir,
            version_id,
            window_index=window.index,
            window_count=window.count,
        )
        for window in windows
    )


def editorial_preview_path(project_dir: Path, version_id: str) -> Path:
    return project_dir / "editorial" / "previews" / f"{version_id}.mp4"


def editorial_subtitle_path(project_dir: Path, version_id: str) -> Path:
    return project_dir / "editorial" / "subtitles" / f"{version_id}.ass"


def create_context_proxy(
    source_path: Path,
    context: ContextSelection,
    output_path: Path,
    runner: Runner = subprocess.run,
) -> None:
    """Create only the already-selected source interval for Gemini, never the full source by default."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.stem}.tmp{output_path.suffix}")
    command = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(source_path),
        "-ss",
        _number(context.source_start),
        "-t",
        _number(context.duration_seconds),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-vf",
        "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-b:v",
        "2500k",
        "-maxrate",
        "2500k",
        "-bufsize",
        "5000k",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(temporary_path),
    ]
    timeout_seconds = scaled_media_work_timeout(
        context.duration_seconds,
        seconds_per_media_second=CONTEXT_PROXY_SECONDS_PER_MEDIA_SECOND,
        minimum_seconds=MIN_CONTEXT_PROXY_TIMEOUT_SECONDS,
    )
    try:
        runner(command, check=True, capture_output=True, text=True, timeout=timeout_seconds)
        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise EditorialResolutionError("The limited AI review copy was not created safely. Nothing was changed.")
        temporary_path.replace(output_path)
    except FileNotFoundError as error:
        raise EditorialResolutionError("FFmpeg is unavailable. Restart the application after installing FFmpeg.") from error
    except subprocess.TimeoutExpired as error:
        raise EditorialResolutionError("Creating the limited AI review copy timed out. Nothing was changed.") from error
    except subprocess.CalledProcessError as error:
        raise EditorialResolutionError("The limited AI review copy could not be created. Nothing was changed.") from error
    finally:
        temporary_path.unlink(missing_ok=True)


class EditorialRevisionService:
    """The one local Phase 9 workflow: disclose, plan, validate, render, and preserve history."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        ledger_service: EditorialLedgerService | None = None,
        client_factory: Callable[[str, str], GeminiEditorialClient] | None = None,
        runner: Runner = subprocess.run,
        framing_analyzer: FramingAnalyzer = analyze_framing,
        renderer: PreviewRenderer | None = None,
        full_renderer: FFmpegFullRenderer | None = None,
    ) -> None:
        self._store = store
        self._settings = settings
        self._ledger = ledger_service or EditorialLedgerService(store)
        self._client_factory = client_factory or _default_gemini_editorial_client
        self._runner = runner
        self._framing_analyzer = framing_analyzer
        self._renderer = renderer or FFmpegPreviewRenderer(runner=runner)
        self._full_renderer = full_renderer or FFmpegFullRenderer(runner=runner)

    def disclosure(self, project_id: str, candidate_id: str) -> EditorialUploadDisclosure:
        project, history, version, notes, context = self._resolution_inputs(project_id, candidate_id)
        del project, history
        windows = context_windows(context)
        return EditorialUploadDisclosure(
            candidate_id=candidate_id,
            version_id=version.id,
            context_kind=context.kind,
            source_start=context.source_start,
            source_end=context.source_end,
            note_count=len(notes),
            window_count=len(windows),
            max_window_seconds=MAX_CONTEXT_WINDOW_SECONDS,
            windows=windows,
        )

    def begin(self, project_id: str, candidate_id: str) -> tuple[ProjectState, bool]:
        _gemini_api_key()
        project, _history, _version, _notes, _context = self._resolution_inputs(project_id, candidate_id)
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
            raise EditorialResolutionError("Another local video operation is already running. Wait for it to finish.")
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.EDITORIAL_RESOLUTION
        project.error = None
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.RESOLVING
        self._store.save(project)
        return project, True

    def begin_final_export(self, project_id: str, candidate_id: str, version_id: str) -> tuple[ProjectState, bool]:
        """Start the separate human-approved full-resolution render for one revised preview."""

        project, history, version = self._export_inputs(project_id, candidate_id, version_id)
        if version.artifacts.output_path:
            return project, False
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
            raise EditorialResolutionError("Another local video operation is already running. Wait for it to finish.")
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.EXPORT
        project.error = None
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str, candidate_id: str) -> ProjectState:
        try:
            api_key = _gemini_api_key()
            project, history, version, notes, context = self._resolution_inputs(project_id, candidate_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            _verify_source_hash(source_path, project.source.sha256)
            windows = context_windows(context)
            proxy_paths = editorial_proxy_paths(project_dir, version.id, context)
            for window, proxy_path in zip(windows, proxy_paths, strict=True):
                if not proxy_path.is_file() or proxy_path.stat().st_size == 0:
                    create_context_proxy(source_path, window.as_selection(), proxy_path, runner=self._runner)
            client = self._client_factory(api_key, self._settings.gemini_model)
            brief = self._ledger.load_brief(project_id)
            words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
            prompt = build_editorial_prompt(
                project,
                version,
                notes,
                context,
                brief,
                words,
                include_transcript=len(proxy_paths) == 1,
            )
            response_schema = editorial_response_schema(project, version, context)
            if len(proxy_paths) == 1:
                response = client.analyze(proxy_paths[0], prompt, response_schema)
            else:
                requests = []
                for window, proxy_path in zip(windows, proxy_paths, strict=True):
                    transcript_lines, compacted = _bounded_editorial_transcript_lines(
                        _words_in_range(words, window.source_start, window.source_end)
                    )
                    requests.append(
                        EditorialContextWindowRequest(
                            window=window,
                            proxy_path=proxy_path,
                            source_sha256=project.source.sha256,
                            version_id=version.id,
                            transcript_evidence=tuple(transcript_lines),
                            transcript_compacted=compacted,
                        )
                    )
                response = client.analyze_windowed(requests, prompt, response_schema)
            plan = validate_editorial_response(project, version, notes, context, brief, words, response.response)
            next_version = _next_version(project, history, version, notes, plan, context, response.usage)
            if plan.action is EditorialAction.ADJUST_CONTIGUOUS_RANGE:
                self._render_revision(project, source_path, next_version, plan)
            self._append_revision(project, history, next_version)
            if response.deletion_warning:
                _append_warning(project, response.deletion_warning)
            if Stage.EDITORIAL_RESOLUTION not in project.completed_stages:
                project.completed_stages.append(Stage.EDITORIAL_RESOLUTION)
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.error = None
            if project.editorial is not None:
                project.editorial.status = EditorialProjectStatus.REVIEWING
            self._store.save(project)
            return project
        except GeminiEditorialError as error:
            return self._record_failure(project_id, str(error), error.deletion_warning)
        except (EditorialResolutionError, EditorialError, RenderError, TranscriptionError) as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError):
            return self._record_failure(project_id, "The improved preview could not be created. Your original clip was not changed. Try again.")

    def run_final_export(self, project_id: str, candidate_id: str, version_id: str) -> ProjectState:
        """Render the exact approved revision at 1080×1920 without a new AI request."""

        try:
            project, history, version = self._export_inputs(project_id, candidate_id, version_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            _verify_source_hash(source_path, project.source.sha256)
            assert version.plan is not None
            output = self._settings.output_dir / project.id / f"{version.id}.mp4"
            self._render_final(project, source_path, version, version.plan, output)
            ledger = self._ledger.load_ledger(project.id)
            ledger_history = next(item for item in ledger.histories if item.candidate_id == history.candidate_id)
            stored = next(item for item in ledger_history.versions if item.id == version.id)
            stored.artifacts = stored.artifacts.model_copy(update={"output_path": f"outputs/{version.id}.mp4"})
            self._ledger.save_ledger(project.id, ledger)
            project.status = ProjectStatus.COMPLETE
            project.active_stage = None
            project.error = None
            if project.editorial is not None:
                project.editorial.status = EditorialProjectStatus.READY_FOR_EXPORT
            self._store.save(project)
            return project
        except (EditorialResolutionError, EditorialError, RenderError, TranscriptionError) as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError):
            return self._record_failure(project_id, "The approved full-quality video could not be created. Try again.")

    def _resolution_inputs(
        self,
        project_id: str,
        candidate_id: str,
    ) -> tuple[ProjectState, CandidateRevisionHistory, RevisionVersion, list[EditorialNote], ContextSelection]:
        project = self._store.load(project_id)
        if project.editorial is None or candidate_id not in project.editorial.selected_candidate_ids:
            raise EditorialResolutionError("Continue to Phase 2 with this kept clip before asking AI to improve it.")
        history = self._ledger.load_history(project_id, candidate_id)
        if history is None:
            raise EditorialResolutionError("This clip has no local editorial record yet.")
        version = history.versions[-1]
        ready_notes = [note for note in history.notes if note.version_id == version.id and note.ready]
        context = self._ledger.select_context(version, ready_notes, project.source.duration_seconds)
        return project, history, version, ready_notes, context

    def _render_revision(
        self,
        project: ProjectState,
        source_path: Path,
        version: RevisionVersion,
        plan: EditorialRevisionPlan,
    ) -> None:
        project_dir = self._store.project_dir(project.id)
        original = _find_candidate(project, version.id.split("-v", maxsplit=1)[0])
        revision_candidate = original.model_copy(update={"start": version.source_start, "end": version.source_end})
        framing = self._framing_analyzer(source_path, revision_candidate, project.source)
        revision_candidate = revision_candidate.model_copy(update={"framing_mode": framing.mode})
        words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
        overlay = plan.overlay
        subtitles = editorial_subtitle_path(project_dir, version.id)
        write_ass_captions(
            words if plan.caption_policy is EditorialCaptionPolicy.SPOKEN_CAPTIONS else [],
            version.source_start,
            version.source_end,
            subtitles,
            overlay_text=overlay.text if overlay else None,
            overlay_start=overlay.start if overlay else None,
            overlay_end=overlay.end if overlay else None,
        )
        output = editorial_preview_path(project_dir, version.id)
        self._renderer.render(
            source_path,
            revision_candidate,
            framing,
            subtitles,
            output,
            render_log_path(project_dir),
            has_audio=project.source.has_audio,
            audio_policy=plan.audio_policy,
        )

    def _render_final(
        self,
        project: ProjectState,
        source_path: Path,
        version: RevisionVersion,
        plan: EditorialRevisionPlan,
        output: Path,
    ) -> None:
        project_dir = self._store.project_dir(project.id)
        original = _find_candidate(project, version.id.split("-v", maxsplit=1)[0])
        revision_candidate = original.model_copy(update={"start": version.source_start, "end": version.source_end})
        framing = self._framing_analyzer(source_path, revision_candidate, project.source)
        revision_candidate = revision_candidate.model_copy(update={"framing_mode": framing.mode})
        words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
        overlay = plan.overlay
        subtitles = editorial_subtitle_path(project_dir, version.id)
        write_ass_captions(
            words if plan.caption_policy is EditorialCaptionPolicy.SPOKEN_CAPTIONS else [],
            version.source_start,
            version.source_end,
            subtitles,
            overlay_text=overlay.text if overlay else None,
            overlay_start=overlay.start if overlay else None,
            overlay_end=overlay.end if overlay else None,
        )
        self._full_renderer.render(
            source_path,
            revision_candidate,
            framing,
            subtitles,
            output,
            render_log_path(project_dir),
            has_audio=project.source.has_audio,
            audio_policy=plan.audio_policy,
        )

    def _append_revision(self, project: ProjectState, history: CandidateRevisionHistory, version: RevisionVersion) -> None:
        ledger = self._ledger.load_ledger(project.id)
        ledger_history = next(item for item in ledger.histories if item.candidate_id == history.candidate_id)
        if ledger_history.versions[-1].id != version.parent_id:
            raise EditorialResolutionError("This clip changed while the AI review was running. Nothing was applied.")
        ledger_history.versions.append(version)
        self._ledger.save_ledger(project.id, ledger)

    def _export_inputs(
        self,
        project_id: str,
        candidate_id: str,
        version_id: str,
    ) -> tuple[ProjectState, CandidateRevisionHistory, RevisionVersion]:
        project = self._store.load(project_id)
        if project.editorial is None or candidate_id not in project.editorial.selected_candidate_ids:
            raise EditorialResolutionError("This clip is not in Phase 2 review.")
        history = self._ledger.load_history(project_id, candidate_id)
        if history is None or not history.versions:
            raise EditorialResolutionError("This clip has no reviewable revision.")
        version = history.versions[-1]
        if version.id != version_id:
            raise EditorialResolutionError("Review the latest improved version before creating the final video.")
        if version.plan is None or version.plan.action is not EditorialAction.ADJUST_CONTIGUOUS_RANGE:
            raise EditorialResolutionError("Only a newly rendered improved preview can be approved for a full-quality video.")
        preview = self._store.project_dir(project.id) / version.artifacts.preview_path
        if not preview.is_file():
            raise EditorialResolutionError("The improved preview is unavailable. Generate it again before approving it.")
        return project, history, version

    def _record_failure(self, project_id: str, message: str, deletion_warning: str | None = None) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.REVIEW
        project.active_stage = None
        project.error = message
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.FAILED
        if deletion_warning:
            _append_warning(project, deletion_warning)
        self._store.save(project)
        return project


def build_editorial_prompt(
    project: ProjectState,
    version: RevisionVersion,
    notes: list[EditorialNote],
    context: ContextSelection,
    brief: EditorialBrief,
    words: list[TranscriptWord],
    *,
    include_transcript: bool = True,
) -> str:
    """Ask Gemini to make one grounded plan, never to operate the local editor."""

    windows = context_windows(context)
    transcript_words = _words_in_range(words, context.source_start, context.source_end)
    visual_only = not transcript_words
    brief_summary = json.dumps(
        {
            "audience": brief.audience,
            "business_goal": brief.business_goal,
            "platforms": brief.platforms,
            "brand_voice": brief.brand_voice,
            "call_to_action": brief.call_to_action,
            "approved_claims": brief.approved_claims,
            "prohibited_claims": brief.prohibited_claims,
            "required_terms": brief.required_terms,
            "avoided_terms": brief.avoided_terms,
            "audio_policy": brief.audio_policy.value,
        },
        ensure_ascii=False,
    )
    note_lines = [
        f"- {note.intent.value} at source {note.source_time:.2f}s: {note.text.strip() or '(no extra text)'}"
        for note in notes
    ]
    transcript_lines, transcript_compacted = _bounded_editorial_transcript_lines(transcript_words)
    if not include_transcript:
        transcript_lines = []
    return "\n".join(
        [
            "You are the editorial analyst for one purpose-built video revision.",
            "Analyze only the uploaded bounded video window or ordered video windows. Return only JSON that matches the supplied schema.",
            "When multiple windows are uploaded, they overlap deliberately and their ordered union is the complete context. Treat repeated overlap as the same source evidence, preserve order, and do not omit a later window.",
            "You cannot edit files, run commands, generate voice, music, B-roll, captions that were not spoken, effects, transitions, posts, or publishing instructions.",
            "Choose only one finite positive contiguous final source range inside the complete uploaded context. Use the user's request, evidence, and complete idea or visual sequence; do not impose a universal duration target.",
            "An overlay is one short factual on-screen label, not dialogue or a spoken caption. It must have evidence from the video/transcript and its start/end are seconds relative to the final short.",
            "Use evidence.supports='boundary' for the clip decision and evidence.supports='overlay' for every on-screen label.",
            "Use approve_as_is only when no boundary, overlay, caption, or audio change is needed. Use needs_user_clarification when the request cannot be supported truthfully.",
            "",
            f"Source hash: {project.source.sha256}",
            f"Candidate ID: {version.id.split('-v', maxsplit=1)[0]}",
            f"Current version ID: {version.id}",
            f"Uploaded source context: {context.source_start:.2f}s–{context.source_end:.2f}s",
            "Uploaded context windows: "
            + json.dumps(
                [
                    {
                        "window_id": window.id,
                        "index": window.index,
                        "count": window.count,
                        "source_start": window.source_start,
                        "source_end": window.source_end,
                    }
                    for window in windows
                ],
                ensure_ascii=False,
            ),
            f"Current short: {version.source_start:.2f}s–{version.source_end:.2f}s",
            f"Source has audio: {'yes' if project.source.has_audio else 'no'}",
            f"Spoken captions available: {'no; this is visual-only' if visual_only else 'yes; only verbatim local words may be captioned'}",
            "User requests:",
            *note_lines,
            "Editorial brief: " + brief_summary,
            (
                "Relevant local transcript"
                + (" (deterministic ordered samples spanning the complete context)" if transcript_compacted else "")
                + ":"
                if transcript_lines
                else "Transcript evidence is supplied independently inside each bounded window."
                if not include_transcript and not visual_only
                else "No usable local speech transcript exists; use visual evidence only."
            ),
            *transcript_lines,
        ]
    )


def editorial_response_schema(
    project: ProjectState,
    version: RevisionVersion,
    context: ContextSelection,
) -> dict[str, object]:
    """Bind provider output identity to the exact local revision under review."""

    return _schema_with_exact_fields(
        GeminiEditorialResponse.model_json_schema(),
        {
            "source_sha256": project.source.sha256,
            "candidate_id": version.id.split("-v", maxsplit=1)[0],
            "version_id": version.id,
            "context_start": context.source_start,
            "context_end": context.source_end,
        },
    )


def _editorial_window_response_schema(
    request: EditorialContextWindowRequest,
) -> dict[str, object]:
    window = request.window
    return _schema_with_exact_fields(
        _EditorialWindowAnalysis.model_json_schema(),
        {
            "source_sha256": request.source_sha256,
            "version_id": request.version_id,
            "window_id": window.id,
            "window_index": window.index,
            "window_count": window.count,
        },
    )


def _schema_with_exact_fields(
    schema: dict[str, object],
    exact_fields: dict[str, object],
) -> dict[str, object]:
    bound = deepcopy(schema)
    properties = bound.get("properties")
    if not isinstance(properties, dict):
        raise EditorialResolutionError("The local editorial response contract is unavailable.")
    for field, value in exact_fields.items():
        field_schema = properties.get(field)
        if not isinstance(field_schema, dict):
            raise EditorialResolutionError("The local editorial response contract is incomplete.")
        field_schema["enum"] = [value]
    return bound


def _bounded_editorial_transcript_lines(
    words: list[TranscriptWord],
) -> tuple[list[str], bool]:
    """Return bounded verbatim evidence distributed across one context window."""

    if len(words) <= MAX_EDITORIAL_TRANSCRIPT_LINES_PER_WINDOW:
        selected = words
        compacted = False
    else:
        window_count = max(
            2,
            MAX_EDITORIAL_TRANSCRIPT_LINES_PER_WINDOW // EDITORIAL_TRANSCRIPT_WINDOW_WORDS,
        )
        max_start = max(0, len(words) - EDITORIAL_TRANSCRIPT_WINDOW_WORDS)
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
                    min(start + EDITORIAL_TRANSCRIPT_WINDOW_WORDS, len(words)),
                )
            }
        )
        selected = [words[index] for index in indices]
        compacted = True
    return (
        [f"[{word.start:.2f}-{word.end:.2f}] {word.text.strip()}" for word in selected],
        compacted,
    )


def validate_editorial_response(
    project: ProjectState,
    version: RevisionVersion,
    notes: list[EditorialNote],
    context: ContextSelection,
    brief: EditorialBrief,
    words: list[TranscriptWord],
    response: GeminiEditorialResponse,
) -> EditorialRevisionPlan:
    """Reject every response that exceeds the bounded, local editing contract."""

    candidate_id = version.id.split("-v", maxsplit=1)[0]
    if response.source_sha256 != project.source.sha256 or response.candidate_id != candidate_id or response.version_id != version.id:
        raise EditorialResolutionError("Gemini returned a plan for a different local clip. Nothing was changed.")
    if not _same_time(response.context_start, context.source_start) or not _same_time(response.context_end, context.source_end):
        raise EditorialResolutionError("Gemini returned a plan for different video context. Nothing was changed.")

    plan = response.plan
    if plan.action is EditorialAction.NEEDS_USER_CLARIFICATION:
        return plan
    assert plan.source_start is not None and plan.source_end is not None
    if not (
        math.isfinite(plan.source_start)
        and math.isfinite(plan.source_end)
        and 0 <= plan.source_start < plan.source_end <= project.source.duration_seconds
    ):
        raise EditorialResolutionError("Gemini proposed invalid clip boundaries. Nothing was changed.")
    duration = plan.source_end - plan.source_start
    if plan.source_start < context.source_start - CONTEXT_TOLERANCE_SECONDS or plan.source_end > context.source_end + CONTEXT_TOLERANCE_SECONDS:
        raise EditorialResolutionError("Gemini proposed boundaries outside the clip that was uploaded. Nothing was changed.")
    if any(
        evidence.start < plan.source_start - CONTEXT_TOLERANCE_SECONDS
        or evidence.end > plan.source_end + CONTEXT_TOLERANCE_SECONDS
        for evidence in plan.evidence
    ):
        raise EditorialResolutionError("Gemini returned evidence outside the proposed final clip. Nothing was changed.")
    if plan.action is EditorialAction.APPROVE_AS_IS:
        if not _same_time(plan.source_start, version.source_start) or not _same_time(plan.source_end, version.source_end):
            raise EditorialResolutionError("An 'approve as is' plan cannot change the clip boundaries.")
        if plan.overlay is not None:
            raise EditorialResolutionError("An 'approve as is' plan cannot add a new overlay.")
    elif not any(evidence.supports is RevisionEvidenceSupport.BOUNDARY for evidence in plan.evidence):
        raise EditorialResolutionError("Gemini did not provide evidence for the requested clip decision. Nothing was changed.")

    final_words = _words_in_range(words, plan.source_start, plan.source_end)
    if not final_words and plan.caption_policy is EditorialCaptionPolicy.SPOKEN_CAPTIONS:
        raise EditorialResolutionError("A visual-only clip cannot receive invented spoken captions. Nothing was changed.")
    if not project.source.has_audio and plan.audio_policy is not EditorialAudioPolicy.NO_AUDIO:
        raise EditorialResolutionError("A source with no audio cannot receive audio cleanup or replacement audio.")
    allowed_audio_policies = {brief.audio_policy}
    if any(note.intent is EditorialNoteIntent.AUDIO_CLEANUP for note in notes) and project.source.has_audio:
        allowed_audio_policies.add(EditorialAudioPolicy.CLEAN_SOURCE_AUDIO)
    if plan.audio_policy not in allowed_audio_policies:
        raise EditorialResolutionError("Gemini proposed an audio treatment you did not request. Nothing was changed.")
    if plan.overlay is not None:
        overlay_requested = any(
            note.intent in {EditorialNoteIntent.CLARIFY_HOOK, EditorialNoteIntent.CAPTION_OR_OVERLAY}
            for note in notes
        ) or bool(brief.call_to_action.strip())
        if not overlay_requested:
            raise EditorialResolutionError("Gemini proposed an on-screen label you did not request. Nothing was changed.")
        if plan.overlay.start < 0 or plan.overlay.end > duration + CONTEXT_TOLERANCE_SECONDS:
            raise EditorialResolutionError("Gemini returned overlay timing outside the final clip. Nothing was changed.")
        evidence = plan.evidence[plan.overlay.evidence_index]
        if evidence.supports is not RevisionEvidenceSupport.OVERLAY:
            raise EditorialResolutionError("Gemini did not provide evidence for the on-screen label. Nothing was changed.")
    if plan.action is EditorialAction.ADJUST_CONTIGUOUS_RANGE and not notes:
        raise EditorialResolutionError("An AI revision requires at least one saved request.")
    if plan.action is EditorialAction.APPROVE_AS_IS:
        expected_caption = EditorialCaptionPolicy.SPOKEN_CAPTIONS if final_words else EditorialCaptionPolicy.NONE
        expected_audio = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO if project.source.has_audio else EditorialAudioPolicy.NO_AUDIO
        if plan.caption_policy is not expected_caption or plan.audio_policy is not expected_audio:
            raise EditorialResolutionError("An 'approve as is' plan cannot change captions or audio.")
    return plan


def _next_version(
    project: ProjectState,
    history: CandidateRevisionHistory,
    parent: RevisionVersion,
    notes: list[EditorialNote],
    plan: EditorialRevisionPlan,
    context: ContextSelection,
    usage: ProviderUsage | None,
) -> RevisionVersion:
    version_number = len(history.versions) + 1
    version_id = f"{history.candidate_id}-v{version_number}"
    if plan.action is EditorialAction.NEEDS_USER_CLARIFICATION:
        source_start, source_end = parent.source_start, parent.source_end
        preview_path = parent.artifacts.preview_path
    elif plan.action is EditorialAction.APPROVE_AS_IS:
        source_start, source_end = parent.source_start, parent.source_end
        preview_path = parent.artifacts.preview_path
    else:
        assert plan.source_start is not None and plan.source_end is not None
        source_start, source_end = plan.source_start, plan.source_end
        preview_path = f"editorial/previews/{version_id}.mp4"
    context_paths = _context_proxy_relative_paths(parent.id, context)
    return RevisionVersion(
        id=version_id,
        parent_id=parent.id,
        source_sha256=project.source.sha256,
        source_start=source_start,
        source_end=source_end,
        note_ids=[note.id for note in notes],
        request_summary=_request_summary(notes, context),
        decision_summary=plan.decision_summary,
        evidence=plan.evidence,
        plan=plan,
        usage=usage,
        artifacts=RevisionArtifacts(
            preview_path=preview_path,
            context_proxy_path=context_paths[0],
            context_proxy_paths=context_paths,
        ),
    )


def _context_proxy_relative_paths(version_id: str, context: ContextSelection) -> list[str]:
    windows = context_windows(context)
    if len(windows) == 1:
        return [f"editorial/proxies/{version_id}-context.mp4"]
    return [
        f"editorial/proxies/{version_id}-context-window-{window.index:04d}-of-{window.count:04d}.mp4"
        for window in windows
    ]


def _words_in_range(words: list[TranscriptWord], start: float, end: float) -> list[TranscriptWord]:
    return [word for word in words if word.end > start and word.start < end]


def _find_candidate(project: ProjectState, candidate_id: str) -> ClipCandidate:
    for candidate in project.candidates:
        if candidate.id == candidate_id:
            return candidate
    raise EditorialResolutionError("The selected clip is no longer available.")


def _project_source_path(project: ProjectState, project_dir: Path) -> Path:
    source_path = (project_dir / project.source.working_path).resolve()
    try:
        source_path.relative_to(project_dir.resolve())
    except ValueError as error:
        raise EditorialResolutionError("The local source path is invalid.") from error
    if not source_path.is_file():
        raise EditorialResolutionError("The local source video is unavailable.")
    return source_path


def _verify_source_hash(source_path: Path, expected_hash: str) -> None:
    digest = hashlib.sha256()
    with source_path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected_hash:
        raise EditorialResolutionError("The local source changed unexpectedly. The AI edit was stopped safely.")


def _provider_usage(interaction: object) -> ProviderUsage | None:
    metadata = getattr(interaction, "usage_metadata", None)
    if metadata is None:
        return None
    input_tokens = _usage_number(metadata, "prompt_token_count")
    output_tokens = _usage_number(metadata, "candidates_token_count")
    total_tokens = _usage_number(metadata, "total_token_count")
    if input_tokens is None and output_tokens is None and total_tokens is None:
        return None
    return ProviderUsage(input_tokens=input_tokens, output_tokens=output_tokens, total_tokens=total_tokens)


def _usage_number(metadata: object, name: str) -> int | None:
    value = getattr(metadata, name, None)
    return value if isinstance(value, int) and value >= 0 else None


def _validation_summary(error: ValidationError) -> str:
    """Expose only schema field names/messages, never raw provider text or hidden reasoning."""

    details: list[str] = []
    for item in error.errors(include_url=False)[:3]:
        location = ".".join(str(part) for part in item.get("loc", ())) or "response"
        message = str(item.get("msg", "invalid value"))
        details.append(f"{location}: {message}")
    return "; ".join(details) or "schema mismatch"


def _request_summary(notes: list[EditorialNote], context: ContextSelection) -> str:
    safe_notes = [
        {"intent": note.intent.value, "source_time": round(note.source_time, 2), "text": note.text.strip()}
        for note in notes
    ]
    return json.dumps(
        {
            "context_kind": context.kind,
            "context_start": round(context.source_start, 2),
            "context_end": round(context.source_end, 2),
            "notes": safe_notes,
        },
        ensure_ascii=False,
        separators=(",", ","),
    )


def _append_warning(project: ProjectState, warning: str | None) -> None:
    if warning and warning not in project.warnings:
        project.warnings.append(warning)


def _same_time(left: float, right: float) -> bool:
    return abs(left - right) <= CONTEXT_TOLERANCE_SECONDS


def _number(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _default_gemini_editorial_client(api_key: str, model_name: str) -> GeminiEditorialClient:
    return GeminiFileEditorialClient(api_key=api_key, model_name=model_name)
