"""Gemini video selection plus local, deterministic clip-boundary correction."""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Callable, Protocol

from pydantic import ValidationError

from .config import Settings
from .models import (
    ClipCandidate,
    GeminiCandidate,
    GeminiSelectionResponse,
    ProjectState,
    ProjectStatus,
    ProviderFailureCategory,
    ProviderFailureRecord,
    ScoreDimensions,
    Stage,
    TranscriptDocument,
    TranscriptWord,
)
from .media import scaled_media_work_timeout
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore, write_json_atomic
from .transcribe import TranscriptionError, load_transcript


ANALYSIS_FILENAME = "analysis.json"
ANALYSIS_PROXY_FILENAME = "analysis-proxy.mp4"
ANALYSIS_PROXY_SECONDS_PER_MEDIA_SECOND = 4.0
MIN_ANALYSIS_PROXY_TIMEOUT_SECONDS = 120
REMOTE_PROCESSING_TIMEOUT_SECONDS = 300
MAX_REMOTE_PROCESSING_TIMEOUT_SECONDS = 3_600
REMOTE_PROCESSING_SECONDS_PER_MEDIA_SECOND = 2.0
REMOTE_POLL_SECONDS = 2
REMOTE_DELETE_RETRY_SECONDS = 1
BOUNDARY_EXTENSION_SECONDS = 3.0
SILENCE_BOUNDARY_SECONDS = 0.3
MAX_OVERLAP_RATIO = 0.6
MAX_TRANSCRIPT_EVIDENCE_LINES = 1_200
TRANSCRIPT_EVIDENCE_WINDOW_WORDS = 30

Runner = Callable[..., subprocess.CompletedProcess[str]]
Sleeper = Callable[[float], None]
Clock = Callable[[], float]


class SelectionError(RuntimeError):
    """A safe Gemini-selection or local-boundary message for the interface."""


class GeminiSelectionError(SelectionError):
    """A selection failure that can also report an unconfirmed remote deletion."""

    def __init__(self, message: str, deletion_warning: str | None = None) -> None:
        super().__init__(message)
        self.deletion_warning = deletion_warning


@dataclass(frozen=True)
class GeminiAnalysisResult:
    """Validated model response plus the only permitted remote-cleanup warning."""

    response: GeminiSelectionResponse
    deletion_warning: str | None = None


@dataclass(frozen=True)
class BoundaryCorrectionResult:
    """Candidates safe for later framing plus an honest no-material explanation when needed."""

    candidates: list[ClipCandidate]
    insufficient_reason: str | None


class GeminiSelectionClient(Protocol):
    """Small test seam around the remote Files and Interactions APIs."""

    def analyze(self, proxy_path: Path, prompt: str) -> GeminiAnalysisResult:
        """Analyze exactly one proxy and return a strict, video-specific response."""


class GeminiFileSelectionClient:
    """Official Gemini Files + Interactions API adapter with immediate cleanup attempts."""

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
        self._processing_timeout_seconds = REMOTE_PROCESSING_TIMEOUT_SECONDS

    def scale_processing_timeout(self, duration_seconds: float) -> None:
        """Scale only the bounded remote-file processing unit for this source."""

        self._processing_timeout_seconds = scaled_media_work_timeout(
            duration_seconds,
            seconds_per_media_second=REMOTE_PROCESSING_SECONDS_PER_MEDIA_SECOND,
            minimum_seconds=REMOTE_PROCESSING_TIMEOUT_SECONDS,
            maximum_seconds=MAX_REMOTE_PROCESSING_TIMEOUT_SECONDS,
        )

    def analyze(self, proxy_path: Path, prompt: str) -> GeminiAnalysisResult:
        client = self._create_client()
        remote_file: object | None = None
        response: GeminiSelectionResponse | None = None
        failure: SelectionError | None = None

        try:
            remote_file = client.files.upload(file=proxy_path)
            remote_file = self._wait_until_active(client, remote_file)
            interaction = client.interactions.create(
                model=self._model_name,
                input=[
                    {
                        "type": "video",
                        "uri": str(getattr(remote_file, "uri")),
                        "mime_type": str(getattr(remote_file, "mime_type")),
                    },
                    {"type": "text", "text": prompt},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": GeminiSelectionResponse.model_json_schema(),
                },
            )
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise SelectionError("Gemini did not return a usable selection response. Retry the analysis.")
            response = GeminiSelectionResponse.model_validate_json(raw_text)
        except SelectionError as error:
            failure = error
        except ValidationError as error:
            failure = SelectionError("Gemini returned an invalid selection response. Retry the analysis.")
        except Exception as error:
            detail = str(error).casefold()
            failure = SelectionError(
                "Gemini quota is currently exhausted for this API key. Check the Gemini rate-limit or billing status, then retry."
                if "429" in detail or "quota" in detail or "rate limit" in detail or "too_many_requests" in detail
                else "Gemini analysis could not be completed. Retry the analysis."
            )

        deletion_warning = self._delete_remote_file(client, remote_file) if remote_file is not None else None
        if failure is not None:
            raise GeminiSelectionError(str(failure), deletion_warning=deletion_warning) from failure
        if response is None:
            raise GeminiSelectionError("Gemini analysis could not be completed. Retry the analysis.", deletion_warning)
        return GeminiAnalysisResult(response=response, deletion_warning=deletion_warning)

    def _create_client(self) -> object:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise SelectionError("The Gemini client package is unavailable. Re-run run.sh and retry.") from error
            factory = genai.Client
        try:
            return factory(api_key=self._api_key)
        except Exception as error:
            raise SelectionError("Gemini could not be prepared. Retry the analysis.") from error

    def _wait_until_active(self, client: object, remote_file: object) -> object:
        remote_name = getattr(remote_file, "name", None)
        if not isinstance(remote_name, str) or not remote_name:
            raise SelectionError("Gemini did not return a valid uploaded file. Retry the analysis.")

        deadline = self._clock() + self._processing_timeout_seconds
        current_file = remote_file
        while True:
            state = _remote_state_name(current_file)
            if state == "ACTIVE":
                return current_file
            if state == "FAILED":
                raise SelectionError("Gemini could not process the analysis copy. Retry the analysis.")
            if self._clock() >= deadline:
                raise SelectionError("Gemini video processing timed out. Retry the analysis.")
            self._sleeper(REMOTE_POLL_SECONDS)
            try:
                current_file = client.files.get(name=remote_name)
            except Exception as error:
                raise SelectionError("Gemini video processing could not be checked. Retry the analysis.") from error

    def _delete_remote_file(self, client: object, remote_file: object) -> str | None:
        remote_name = getattr(remote_file, "name", None)
        if not isinstance(remote_name, str) or not remote_name:
            return "The temporary Gemini analysis file could not be identified for deletion."
        for attempt in range(2):
            try:
                client.files.delete(name=remote_name)
                return None
            except Exception:
                if attempt == 0:
                    self._sleeper(REMOTE_DELETE_RETRY_SECONDS)
        return "Gemini analysis completed, but deletion of its temporary remote file could not be confirmed."


def analysis_path(project_dir: Path) -> Path:
    return project_dir / ANALYSIS_FILENAME


def analysis_proxy_path(project_dir: Path) -> Path:
    return project_dir / ANALYSIS_PROXY_FILENAME


def load_analysis(project_dir: Path) -> GeminiSelectionResponse:
    path = analysis_path(project_dir)
    if not path.is_file():
        raise SelectionError("The saved local Gemini analysis is unavailable.")
    try:
        return GeminiSelectionResponse.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SelectionError("The saved local Gemini analysis could not be read safely.") from error


def create_analysis_proxy(
    source_path: Path,
    proxy_path: Path,
    *,
    duration_seconds: float,
    runner: Runner = subprocess.run,
) -> None:
    """Make the only remote-bound asset: a bounded H.264/AAC video proxy."""

    command = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(source_path),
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
        str(proxy_path),
    ]
    timeout_seconds = scaled_media_work_timeout(
        duration_seconds,
        seconds_per_media_second=ANALYSIS_PROXY_SECONDS_PER_MEDIA_SECOND,
        minimum_seconds=MIN_ANALYSIS_PROXY_TIMEOUT_SECONDS,
    )
    try:
        runner(command, check=True, capture_output=True, text=True, timeout=timeout_seconds)
    except FileNotFoundError as error:
        raise SelectionError("FFmpeg is unavailable. Restart the application after installing FFmpeg.") from error
    except subprocess.TimeoutExpired as error:
        raise SelectionError("Creating the Gemini analysis copy timed out. Retry the analysis.") from error
    except subprocess.CalledProcessError as error:
        raise SelectionError("The Gemini analysis copy could not be created. Retry the analysis.") from error
    if not proxy_path.is_file() or proxy_path.stat().st_size == 0:
        raise SelectionError("The Gemini analysis copy was not created safely. Retry the analysis.")


def build_selection_prompt(
    transcript: TranscriptDocument,
    request_description: str,
    strategy_summary: str = "",
) -> str:
    """Give Gemini the source-specific transcript or explicit visual-only context and rubric."""

    request = request_description.strip() or "Find the strongest self-contained moments for a clear, useful short video."
    transcript_lines, transcript_compacted = _transcript_evidence_lines(
        _transcript_words(transcript)
    )
    prompt_lines = [
            "Select self-contained excerpts from the provided source video.",
            "Use spoken meaning, audio delivery, visible action, expressions, on-screen",
            "content, and the user's request. Do not rewrite speech, invent a call to",
            "action, or claim to predict virality. A candidate must begin intelligibly,",
            "finish a complete thought, and contain a clear reason to watch. Return no",
            "candidate rather than forcing weak material.",
            "",
            f"Source duration: {transcript.duration_seconds:.2f} seconds.",
            f"User request: {request}",
            f"Saved strategy:\n{strategy_summary.strip() or 'No additional planning decisions were saved.'}",
            "Return every strong, non-duplicative candidate the source supports. Do not target a quota.",
            "Choose each candidate's duration from the saved outcome and the complete source-supported thought or visual sequence. A candidate may be any positive contiguous interval inside the source, including the complete source. Do not impose a universal minimum, maximum, or preferred duration.",
            "Score each candidate from 0 to 5 for hook, self_contained, value, ending, energy, visual_interest, and request_fit.",
            "Return only the requested JSON schema. Do not return overall score, transcript text, framing choices, or post copy.",
        ]
    if _single_continuous_output_requested(request_description, strategy_summary):
        prompt_lines.extend(
            [
                "HARD USER CONSTRAINT: Return exactly one continuous candidate, not multiple clips or sections.",
                "Preserve the complete informative sequence requested by the user. Trim only setup or stopping material at the source edges when that is genuinely necessary, and explain any such edge trim in the candidate reason.",
                "Do not target a preset duration. The user will review the proposed continuous boundaries before later editing or export.",
            ]
        )
    if transcript_lines:
        prompt_lines.extend(
            [
                "Use the actual uploaded video for visual and audio context; use this timestamped transcript to locate speech:",
                (
                    "The transcript evidence below is a deterministic set of ordered verbatim windows spanning the complete source; watch the uploaded video for speech between sampled windows."
                    if transcript_compacted
                    else "The complete local word transcript follows."
                ),
                *transcript_lines,
            ]
        )
    else:
        prompt_lines.extend(
            [
                "This source has no usable spoken transcript. Select visual-only moments from the uploaded video.",
                "Do not infer or return speech or caption text. Use actual visual changes, on-screen content, and the user request to choose source timestamps.",
            ]
        )
    return "\n".join(prompt_lines)


def correct_candidates(
    response: GeminiSelectionResponse,
    transcript: TranscriptDocument,
    source_duration: float,
    *,
    single_continuous_output: bool = False,
) -> BoundaryCorrectionResult:
    """Turn Gemini positions into word-aligned or validated visual-only candidates."""

    words = _transcript_words(transcript)
    if single_continuous_output and len(response.candidates) != 1:
        raise SelectionError(
            "Gemini did not return the one continuous candidate required by the saved plan. "
            "Nothing was changed. Retry the analysis."
        )

    if not response.candidates:
        if single_continuous_output:
            raise SelectionError(
                "Gemini did not find a continuous candidate matching the saved plan. "
                "Nothing was changed. Review the plan or retry the analysis."
            )

    corrected: list[ClipCandidate] = []
    for raw_candidate in response.candidates:
        candidate = (
            _correct_candidate(raw_candidate, words, source_duration, len(corrected) + 1)
            if words
            else _correct_visual_candidate(raw_candidate, source_duration, len(corrected) + 1)
        )
        if candidate is not None:
            corrected.append(candidate)

    corrected.sort(key=lambda candidate: candidate.scores.overall, reverse=True)
    deduplicated: list[ClipCandidate] = []
    for candidate in corrected:
        if any(_overlap_ratio(candidate, kept) > MAX_OVERLAP_RATIO for kept in deduplicated):
            continue
        deduplicated.append(candidate)

    numbered = [
        candidate.model_copy(update={"id": f"clip-{index:02d}"})
        for index, candidate in enumerate(deduplicated, start=1)
    ]
    insufficient_reason = response.insufficient_reason
    if not numbered and response.candidates:
        requirement = (
            "source-contained word-boundary"
            if words
            else "finite source-contained visual-timestamp"
        )
        insufficient_reason = f"Gemini suggested moments, but none met the required local {requirement} checks."
    return BoundaryCorrectionResult(candidates=numbered, insufficient_reason=insufficient_reason)


class SelectionService:
    """Persisted Gemini selection, local correction, and retry-safe project state."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        client_factory: Callable[[str, str], GeminiSelectionClient] | None = None,
        runner: Runner = subprocess.run,
    ) -> None:
        self._store = store
        self._settings = settings
        self._client_factory = client_factory or _default_gemini_client
        self._runner = runner

    def begin(self, project_id: str) -> tuple[ProjectState, bool]:
        """Validate local prerequisites and the API key only when Generate is clicked."""

        _gemini_api_key()
        project = self._store.load(project_id)
        project_dir = self._store.project_dir(project.id)
        if Stage.TRANSCRIPTION not in project.completed_stages:
            raise SelectionError("Create the local transcript before requesting Gemini clip suggestions.")
        try:
            load_transcript(project_dir)
        except TranscriptionError as error:
            raise SelectionError("The local transcript is unavailable. Retry transcription before Gemini analysis.") from error

        if self._valid_completed_analysis(project, project_dir):
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.error = None
            self._store.save(project)
            return project, False

        for stage in (Stage.SELECTION, Stage.BOUNDARIES):
            if stage in project.completed_stages:
                project.completed_stages.remove(stage)
        project.status = ProjectStatus.ANALYZING
        project.active_stage = Stage.SELECTION
        project.error = None
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str) -> ProjectState:
        """Create/upload/select/delete/correct as one guarded operation after begin()."""

        try:
            api_key = _gemini_api_key()
            project = self._store.load(project_id)
            project_dir = self._store.project_dir(project.id)
            transcript = load_transcript(project_dir)
            source_path = _project_source_path(project, project_dir)
            proxy_path = analysis_proxy_path(project_dir)
            create_analysis_proxy(
                source_path,
                proxy_path,
                duration_seconds=project.source.duration_seconds,
                runner=self._runner,
            )

            client = self._client_factory(api_key, self._settings.gemini_model)
            scale_remote_timeout = getattr(client, "scale_processing_timeout", None)
            if callable(scale_remote_timeout):
                scale_remote_timeout(project.source.duration_seconds)
            analysis_result = client.analyze(
                proxy_path,
                build_selection_prompt(
                    transcript,
                    project.request.description,
                    project.request.strategy_summary,
                ),
            )
            write_json_atomic(analysis_path(project_dir), analysis_result.response.model_dump(mode="json"))
            correction = correct_candidates(
                analysis_result.response,
                transcript,
                project.source.duration_seconds,
                single_continuous_output=_single_continuous_output_requested(
                    project.request.description,
                    project.request.strategy_summary,
                ),
            )
            project.candidates = correction.candidates
            _replace_selection_warning(project, analysis_result.deletion_warning)
            if correction.insufficient_reason:
                _append_warning(project, correction.insufficient_reason)
            for stage in (Stage.SELECTION, Stage.BOUNDARIES):
                if stage not in project.completed_stages:
                    project.completed_stages.append(stage)
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.error = None
            self._store.save(project)
            proxy_path.unlink(missing_ok=True)
            return project
        except GeminiSelectionError as error:
            return self._record_failure(project_id, str(error), error.deletion_warning)
        except (SelectionError, TranscriptionError) as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError):
            return self._record_failure(project_id, "Gemini clip selection could not be completed. Retry the analysis.")

    @staticmethod
    def _valid_completed_analysis(project: ProjectState, project_dir: Path) -> bool:
        if Stage.SELECTION not in project.completed_stages or Stage.BOUNDARIES not in project.completed_stages:
            return False
        try:
            load_analysis(project_dir)
        except SelectionError:
            return False
        return True

    def _record_failure(self, project_id: str, message: str, deletion_warning: str | None = None) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.FAILED
        project.active_stage = Stage.SELECTION
        project.error = message
        if "gemini" in message.casefold():
            quota = "quota" in message.casefold() or "rate-limit" in message.casefold()
            project.last_provider_failure = ProviderFailureRecord(
                operation="clip_selection",
                model=self._settings.gemini_model,
                http_status=429 if quota else None,
                category=(
                    ProviderFailureCategory.QUOTA_OR_RATE_LIMIT
                    if quota
                    else ProviderFailureCategory.PROVIDER_UNAVAILABLE
                ),
            )
        _replace_selection_warning(project, deletion_warning)
        self._store.save(project)
        return project


def _default_gemini_client(api_key: str, model_name: str) -> GeminiSelectionClient:
    return GeminiFileSelectionClient(api_key=api_key, model_name=model_name)


def _gemini_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SelectionError("Set GEMINI_API_KEY before requesting Gemini clip suggestions.")
    return api_key


def _remote_state_name(remote_file: object) -> str:
    state = getattr(remote_file, "state", None)
    name = getattr(state, "name", state)
    return str(name or "").upper()


def _transcript_words(transcript: TranscriptDocument) -> list[TranscriptWord]:
    return [word for segment in transcript.segments for word in segment.words]


def _single_continuous_output_requested(
    request_description: str,
    strategy_summary: str,
) -> bool:
    """Recognize an explicit saved instruction for one continuous output."""

    structured_summary = strategy_summary.split(
        "\n\nSaved planning conversation:",
        maxsplit=1,
    )[0]
    normalized = " ".join(
        f"{request_description}\n{structured_summary}".casefold().replace("’", "'").split()
    )
    direct_phrases = (
        "single continuous video",
        "full continuous video",
        "keep the full continuous",
        "keep the full source",
        "preserve the full source",
        "do not cut this into",
        "don't cut this into",
        "do not cut the video",
        "don't cut the video",
        "do not slice this",
        "don't slice this",
        "do not slice into",
        "don't slice into",
    )
    return any(phrase in normalized for phrase in direct_phrases)


def _transcript_evidence_lines(
    words: list[TranscriptWord],
) -> tuple[list[str], bool]:
    """Return verbatim ordered evidence with deterministic full-timeline sampling."""

    if len(words) <= MAX_TRANSCRIPT_EVIDENCE_LINES:
        selected = words
        compacted = False
    else:
        window_count = max(
            2,
            MAX_TRANSCRIPT_EVIDENCE_LINES // TRANSCRIPT_EVIDENCE_WINDOW_WORDS,
        )
        max_start = max(0, len(words) - TRANSCRIPT_EVIDENCE_WINDOW_WORDS)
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
                    min(start + TRANSCRIPT_EVIDENCE_WINDOW_WORDS, len(words)),
                )
            }
        )
        selected = [words[index] for index in indices]
        compacted = True
    return (
        [
            f"[{word.start:.2f}-{word.end:.2f}] {word.text.strip()}"
            for word in selected
        ],
        compacted,
    )


def _valid_source_range(start: float, end: float, source_duration: float) -> bool:
    return (
        math.isfinite(start)
        and math.isfinite(end)
        and math.isfinite(source_duration)
        and source_duration > 0
        and 0 <= start < end <= source_duration
    )


def _correct_candidate(
    raw: GeminiCandidate,
    words: list[TranscriptWord],
    source_duration: float,
    sequence: int,
) -> ClipCandidate | None:
    if not all(
        math.isfinite(value)
        for value in (raw.coarse_start, raw.coarse_end, source_duration)
    ):
        return None
    coarse_start = min(max(raw.coarse_start, 0.0), source_duration)
    coarse_end = min(max(raw.coarse_end, 0.0), source_duration)
    if coarse_start >= coarse_end:
        return None

    matching_indices = [
        index for index, word in enumerate(words) if word.end > coarse_start and word.start < coarse_end
    ]
    if not matching_indices:
        return None
    first_index, last_index = matching_indices[0], matching_indices[-1]
    start = _preferred_start(words, first_index, coarse_start)
    end = _preferred_end(words, last_index, coarse_end)
    if not _valid_source_range(start, end, source_duration):
        return None

    selected_words = [word for word in words if word.end > start and word.start < end]
    transcript_text = re.sub(r"\s+", " ", "".join(word.text for word in selected_words)).strip()
    if not transcript_text:
        return None
    score_values = raw.scores.model_dump()
    overall = round(sum(score_values.values()) / len(score_values), 2)
    return ClipCandidate(
        id=f"clip-{sequence:02d}",
        coarse_start=coarse_start,
        coarse_end=coarse_end,
        start=start,
        end=end,
        title=raw.title.strip(),
        reason=raw.reason.strip(),
        transcript=transcript_text,
        scores=ScoreDimensions(**score_values, overall=overall),
        framing_mode=None,
    )


def _correct_visual_candidate(
    raw: GeminiCandidate,
    source_duration: float,
    sequence: int,
) -> ClipCandidate | None:
    """Keep Gemini's video-derived times when there are no words to snap against."""

    if not all(
        math.isfinite(value)
        for value in (raw.coarse_start, raw.coarse_end, source_duration)
    ):
        return None
    start = min(max(raw.coarse_start, 0.0), source_duration)
    end = min(max(raw.coarse_end, 0.0), source_duration)
    if not _valid_source_range(start, end, source_duration):
        return None
    score_values = raw.scores.model_dump()
    overall = round(sum(score_values.values()) / len(score_values), 2)
    return ClipCandidate(
        id=f"clip-{sequence:02d}",
        coarse_start=start,
        coarse_end=end,
        start=start,
        end=end,
        title=raw.title.strip(),
        reason=raw.reason.strip(),
        transcript="",
        scores=ScoreDimensions(**score_values, overall=overall),
        framing_mode=None,
    )


def _preferred_start(words: list[TranscriptWord], first_index: int, coarse_start: float) -> float:
    for index in range(first_index, -1, -1):
        if coarse_start - words[index].start > BOUNDARY_EXTENSION_SECONDS:
            break
        if index == 0 or _is_boundary_after(words, index - 1):
            return words[index].start
    return words[first_index].start


def _preferred_end(words: list[TranscriptWord], last_index: int, coarse_end: float) -> float:
    for index in range(last_index, len(words)):
        if words[index].end - coarse_end > BOUNDARY_EXTENSION_SECONDS:
            break
        if index == len(words) - 1 or _is_boundary_after(words, index):
            return words[index].end
    return words[last_index].end


def _is_boundary_after(words: list[TranscriptWord], index: int) -> bool:
    text = words[index].text.strip()
    if text.endswith((".", "!", "?")):
        return True
    if index + 1 < len(words):
        return words[index + 1].start - words[index].end >= SILENCE_BOUNDARY_SECONDS
    return True


def _overlap_ratio(first: ClipCandidate, second: ClipCandidate) -> float:
    overlap = max(0.0, min(first.end, second.end) - max(first.start, second.start))
    return overlap / min(first.end - first.start, second.end - second.start)


def _project_source_path(project: ProjectState, project_dir: Path) -> Path:
    source_path = (project_dir / project.source.working_path).resolve()
    try:
        source_path.relative_to(project_dir.resolve())
    except ValueError as error:
        raise SelectionError("The saved local source path is unsafe.") from error
    if not source_path.is_file():
        raise SelectionError("The saved local source video is unavailable.")
    return source_path


def _append_warning(project: ProjectState, warning: str) -> None:
    if warning not in project.warnings:
        project.warnings.append(warning)


def _replace_selection_warning(project: ProjectState, warning: str | None) -> None:
    prefix = "Gemini analysis completed, but deletion"
    project.warnings = [item for item in project.warnings if not item.startswith(prefix)]
    if warning:
        _append_warning(project, warning)
