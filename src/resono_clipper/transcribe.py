"""Local word-timestamp transcription for one prepared project."""

from __future__ import annotations

import subprocess
from math import isclose
from pathlib import Path
from typing import Callable, Protocol

from pydantic import ValidationError

from .config import Settings
from .media import scaled_media_work_timeout
from .models import (
    ProjectState,
    ProjectStatus,
    Stage,
    TranscriptDocument,
    TranscriptSegment,
    TranscriptWord,
    TranscriptionResult,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore, write_json_atomic


TRANSCRIPT_FILENAME = "transcript.json"
TEMPORARY_AUDIO_FILENAME = "transcription.wav"
AUDIO_EXTRACTION_SECONDS_PER_MEDIA_SECOND = 2.0
MIN_AUDIO_EXTRACTION_TIMEOUT_SECONDS = 120

Runner = Callable[..., subprocess.CompletedProcess[str]]
ModelFactory = Callable[..., object]


class TranscriptionError(RuntimeError):
    """A safe transcription message suitable for the local interface."""


class NoUsableSpeechError(TranscriptionError):
    """The source is valid, but no local word transcript can be produced."""


class Transcriber(Protocol):
    """Minimal seam for tests; it deliberately has no web or framework layer."""

    def transcribe(self, audio_path: Path, model_name: str) -> TranscriptionResult:
        """Return timestamped local speech segments from a PCM WAV file."""


class FasterWhisperTranscriber:
    """CPU/int8 faster-whisper adapter, loaded only when transcription is requested."""

    def __init__(self, model_factory: ModelFactory | None = None) -> None:
        self._model_factory = model_factory
        self._model: object | None = None
        self._loaded_model_name: str | None = None

    def transcribe(self, audio_path: Path, model_name: str) -> TranscriptionResult:
        model = self._load_model(model_name)
        try:
            segments, info = model.transcribe(
                str(audio_path),
                language="en",
                beam_size=5,
                vad_filter=True,
                word_timestamps=True,
            )
            normalized_segments = [self._normalize_segment(segment) for segment in segments]
        except TranscriptionError:
            raise
        except Exception as error:
            raise TranscriptionError("Local transcription could not be completed. Retry the transcription.") from error

        if not normalized_segments:
            raise NoUsableSpeechError("No usable English speech was detected in this video.")

        language = str(getattr(info, "language", "") or "en")
        try:
            return TranscriptionResult(language=language, segments=normalized_segments)
        except ValidationError as error:
            raise TranscriptionError("Local transcription returned invalid timestamps. Retry the transcription.") from error

    def _load_model(self, model_name: str) -> object:
        if self._model is not None and self._loaded_model_name == model_name:
            return self._model

        factory = self._model_factory
        if factory is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as error:
                raise TranscriptionError("The local transcription package is unavailable. Re-run run.sh and retry.") from error
            factory = WhisperModel

        try:
            self._model = factory(model_name, device="cpu", compute_type="int8")
            self._loaded_model_name = model_name
            return self._model
        except Exception as error:
            raise TranscriptionError("The local transcription model could not be prepared. Retry the transcription.") from error

    @staticmethod
    def _normalize_segment(raw_segment: object) -> TranscriptSegment:
        raw_words = getattr(raw_segment, "words", None)
        if not raw_words:
            raise TranscriptionError("Local transcription did not return word timestamps. Retry the transcription.")

        try:
            words = _normalize_words(list(raw_words))
            return TranscriptSegment(
                start=float(getattr(raw_segment, "start")),
                end=float(getattr(raw_segment, "end")),
                text=str(getattr(raw_segment, "text")),
                words=words,
            )
        except (TypeError, ValueError, ValidationError) as error:
            raise TranscriptionError("Local transcription returned invalid word timestamps. Retry the transcription.") from error


def _normalize_words(raw_words: list[object]) -> list[TranscriptWord]:
    """Preserve Whisper words while repairing its narrow zero-length boundary defect."""

    parsed = [
        {
            "text": str(getattr(raw_word, "word")),
            "start": float(getattr(raw_word, "start")),
            "end": float(getattr(raw_word, "end")),
        }
        for raw_word in raw_words
    ]

    for index, word in enumerate(parsed):
        start = float(word["start"])
        end = float(word["end"])
        if not isclose(start, end, abs_tol=1e-6):
            continue
        if index + 1 >= len(parsed):
            raise ValueError("final word has no positive timestamp interval")

        following = parsed[index + 1]
        following_start = float(following["start"])
        following_end = float(following["end"])
        if following_start < start or following_end <= start:
            raise ValueError("zero-length word has no repairable following interval")

        if isclose(following_start, start, abs_tol=1e-6):
            boundary = start + ((following_end - start) / 2)
            word["end"] = boundary
            following["start"] = boundary
        else:
            word["end"] = following_start

    return [
        TranscriptWord(
            text=str(word["text"]),
            start=float(word["start"]),
            end=float(word["end"]),
        )
        for word in parsed
    ]


def transcript_path(project_dir: Path) -> Path:
    """Return the fixed, local transcript artifact path for one project."""

    return project_dir / TRANSCRIPT_FILENAME


def temporary_audio_path(project_dir: Path) -> Path:
    """Return the fixed, replaceable local PCM WAV path for one project."""

    return project_dir / TEMPORARY_AUDIO_FILENAME


def load_transcript(project_dir: Path) -> TranscriptDocument:
    """Load a persisted transcript only when it remains structurally safe to reuse."""

    path = transcript_path(project_dir)
    if not path.is_file():
        raise TranscriptionError("The saved local transcript is unavailable.")
    try:
        return TranscriptDocument.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise TranscriptionError("The saved local transcript could not be read safely.") from error


def extract_pcm_audio(
    source_path: Path,
    audio_path: Path,
    *,
    duration_seconds: float,
    runner: Runner = subprocess.run,
) -> None:
    """Create the one temporary 16 kHz mono PCM WAV file used by faster-whisper."""

    command = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(source_path),
        "-map",
        "0:a:0",
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(audio_path),
    ]
    timeout_seconds = scaled_media_work_timeout(
        duration_seconds,
        seconds_per_media_second=AUDIO_EXTRACTION_SECONDS_PER_MEDIA_SECOND,
        minimum_seconds=MIN_AUDIO_EXTRACTION_TIMEOUT_SECONDS,
    )
    try:
        runner(command, check=True, capture_output=True, text=True, timeout=timeout_seconds)
    except FileNotFoundError as error:
        raise TranscriptionError("FFmpeg is unavailable. Restart the application after installing FFmpeg.") from error
    except subprocess.TimeoutExpired as error:
        raise TranscriptionError("Audio extraction timed out. Retry the transcription.") from error
    except subprocess.CalledProcessError as error:
        raise TranscriptionError("Audio could not be extracted from this video. Retry the transcription.") from error

    if not audio_path.is_file() or audio_path.stat().st_size == 0:
        raise TranscriptionError("Audio extraction did not produce a usable local file. Retry the transcription.")


class TranscriptionService:
    """Persisted Stage 2 work with safe resume behavior and no separate worker process."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        transcriber: Transcriber | None = None,
        runner: Runner = subprocess.run,
    ) -> None:
        self._store = store
        self._settings = settings
        self._transcriber = transcriber or FasterWhisperTranscriber()
        self._runner = runner

    def begin(self, project_id: str) -> tuple[ProjectState, bool]:
        """Mark a project active, or reuse a valid completed transcript without rerunning it."""

        project = self._store.load(project_id)
        project_dir = self._store.project_dir(project.id)
        if self._valid_transcript_exists(project, project_dir):
            if Stage.TRANSCRIPTION not in project.completed_stages:
                project.completed_stages.append(Stage.TRANSCRIPTION)
            project.status = ProjectStatus.READY
            project.active_stage = None
            project.error = None
            self._store.save(project)
            return project, False

        if Stage.TRANSCRIPTION in project.completed_stages:
            project.completed_stages.remove(Stage.TRANSCRIPTION)
        project.status = ProjectStatus.ANALYZING
        project.active_stage = Stage.TRANSCRIPTION
        project.error = None
        self._store.save(project)
        return project, True

    def transcribe_project(self, project_id: str) -> ProjectState:
        """Run Stage 2 synchronously; the HTTP layer places this in its one background thread."""

        _, should_run = self.begin(project_id)
        if not should_run:
            return self._store.load(project_id)
        return self.run_started(project_id)

    def run_started(self, project_id: str) -> ProjectState:
        """Run a previously marked transcription and retain retryable artifacts after failure."""

        try:
            project = self._store.load(project_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            audio_path = temporary_audio_path(project_dir)

            if not project.source.has_audio:
                transcript = _visual_only_transcript(project)
                _append_visual_only_warning(project)
            else:
                extract_pcm_audio(
                    source_path,
                    audio_path,
                    duration_seconds=project.source.duration_seconds,
                    runner=self._runner,
                )
                try:
                    result = self._transcriber.transcribe(audio_path, self._settings.whisper_model)
                except NoUsableSpeechError:
                    transcript = _visual_only_transcript(project)
                    _append_visual_only_warning(project)
                else:
                    transcript = TranscriptDocument(
                        model=self._settings.whisper_model,
                        language=result.language,
                        duration_seconds=project.source.duration_seconds,
                        segments=result.segments,
                    )
            write_json_atomic(transcript_path(project_dir), transcript.model_dump(mode="json"))

            if Stage.TRANSCRIPTION not in project.completed_stages:
                project.completed_stages.append(Stage.TRANSCRIPTION)
            project.status = ProjectStatus.READY
            project.active_stage = None
            project.error = None
            self._store.save(project)
            audio_path.unlink(missing_ok=True)
            return project
        except TranscriptionError as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValidationError) as error:
            return self._record_failure(
                project_id,
                "Local transcription could not be completed. Check available disk space and retry.",
            )

    @staticmethod
    def _valid_transcript_exists(project: ProjectState, project_dir: Path) -> bool:
        try:
            transcript = load_transcript(project_dir)
        except TranscriptionError:
            return False
        return abs(transcript.duration_seconds - project.source.duration_seconds) < 0.001

    def _record_failure(self, project_id: str, message: str) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.FAILED
        project.active_stage = Stage.TRANSCRIPTION
        project.error = message
        self._store.save(project)
        return project


VISUAL_ONLY_WARNING = (
    "No usable speech was detected. Continuing in visual-only mode; spoken captions and word-boundary snapping are unavailable."
)


def _visual_only_transcript(project: ProjectState) -> TranscriptDocument:
    return TranscriptDocument(
        model="none",
        language="none",
        duration_seconds=project.source.duration_seconds,
        segments=[],
    )


def _append_visual_only_warning(project: ProjectState) -> None:
    if VISUAL_ONLY_WARNING not in project.warnings:
        project.warnings.append(VISUAL_ONLY_WARNING)


def _project_source_path(project: ProjectState, project_dir: Path) -> Path:
    """Resolve only the internally stored source path inside its own project directory."""

    source_path = (project_dir / project.source.working_path).resolve()
    try:
        source_path.relative_to(project_dir.resolve())
    except ValueError as error:
        raise TranscriptionError("The saved local source path is unsafe.") from error
    if not source_path.is_file():
        raise TranscriptionError("The saved local source video is unavailable.")
    return source_path
