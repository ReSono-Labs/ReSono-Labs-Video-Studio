from __future__ import annotations

from pathlib import Path
import subprocess
from threading import Event
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from resono_clipper.app import create_app
from resono_clipper.models import ProjectStatus, Stage, TranscriptDocument, TranscriptSegment, TranscriptWord, TranscriptionResult
from resono_clipper.projects import ProjectStore
from resono_clipper.render import PreviewService
from resono_clipper.select import SelectionService
from resono_clipper.transcribe import (
    FasterWhisperTranscriber,
    NoUsableSpeechError,
    TranscriptionError,
    TranscriptionService,
    temporary_audio_path,
    transcript_path,
)

from .conftest import ReadyInterviewService, project_state, source_info


class FakeTranscriber:
    def __init__(self, result: TranscriptionResult, completed: Event | None = None) -> None:
        self.result = result
        self.completed = completed
        self.calls = 0

    def transcribe(self, _audio_path: Path, _model_name: str) -> TranscriptionResult:
        self.calls += 1
        if self.completed is not None:
            self.completed.set()
        return self.result


class NoSpeechTranscriber:
    def __init__(self) -> None:
        self.calls = 0

    def transcribe(self, _audio_path: Path, _model_name: str) -> TranscriptionResult:
        self.calls += 1
        raise NoUsableSpeechError("No usable English speech was detected in this video.")


def _result() -> TranscriptionResult:
    return TranscriptionResult(
        language="en",
        segments=[
            TranscriptSegment(
                start=1.0,
                end=3.0,
                text="A complete thought.",
                words=[
                    TranscriptWord(text=" A", start=1.0, end=1.4),
                    TranscriptWord(text=" complete", start=1.4, end=2.1),
                    TranscriptWord(text=" thought.", start=2.1, end=3.0),
                ],
            )
        ],
    )


def _audio_runner(commands: list[list[str]]):
    def runner(command, *_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        Path(command[-1]).write_bytes(b"temporary PCM WAV fixture")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    return runner


def _prepared_project(settings):
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"unchanged source bytes")
    project = project_state(project_id)
    project.completed_stages = [Stage.INTAKE]
    store.save(project)
    return store, project_id, project_dir


def test_transcription_persists_valid_words_and_removes_temporary_audio(settings) -> None:
    store, project_id, project_dir = _prepared_project(settings)
    commands: list[list[str]] = []
    transcriber = FakeTranscriber(_result())
    service = TranscriptionService(store, settings, transcriber=transcriber, runner=_audio_runner(commands))

    project = service.transcribe_project(project_id)
    transcript = TranscriptDocument.model_validate_json(transcript_path(project_dir).read_text(encoding="utf-8"))

    assert project.status is ProjectStatus.READY
    assert project.active_stage is None
    assert Stage.TRANSCRIPTION in project.completed_stages
    assert transcript.model == "small.en"
    assert transcript.segments[0].words[1].text == " complete"
    assert not temporary_audio_path(project_dir).exists()
    assert commands == [
        [
            "ffmpeg",
            "-y",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(project_dir / "source.mp4"),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(temporary_audio_path(project_dir)),
        ]
    ]


def test_faster_whisper_adapter_uses_required_cpu_word_timestamp_options(tmp_path: Path) -> None:
    created: list[tuple[str, str, str]] = []
    calls: list[tuple[str, dict[str, object]]] = []

    class FakeModel:
        def transcribe(self, audio_name: str, **kwargs: object):
            calls.append((audio_name, kwargs))
            segments = iter(
                [
                    SimpleNamespace(
                        start=1.0,
                        end=2.0,
                        text=" A complete point.",
                        words=[
                            SimpleNamespace(word=" A", start=1.0, end=1.2),
                            SimpleNamespace(word=" point.", start=1.2, end=2.0),
                        ],
                    )
                ]
            )
            return segments, SimpleNamespace(language="en")

    def model_factory(model_name: str, *, device: str, compute_type: str) -> FakeModel:
        created.append((model_name, device, compute_type))
        return FakeModel()

    audio_path = tmp_path / "transcription.wav"
    adapter = FasterWhisperTranscriber(model_factory=model_factory)
    result = adapter.transcribe(audio_path, "small.en")

    assert created == [("small.en", "cpu", "int8")]
    assert calls == [
        (
            str(audio_path),
            {"language": "en", "beam_size": 5, "vad_filter": True, "word_timestamps": True},
        )
    ]
    assert result.segments[0].words[-1].end == 2.0


def test_faster_whisper_adapter_repairs_an_exact_zero_length_word(tmp_path: Path) -> None:
    class FakeModel:
        def transcribe(self, _audio_name: str, **_kwargs: object):
            segments = iter(
                [
                    SimpleNamespace(
                        start=14.96,
                        end=15.86,
                        text=" A complete phrase.",
                        words=[
                            SimpleNamespace(word=" A", start=14.96, end=14.96),
                            SimpleNamespace(word=" complete", start=14.96, end=15.12),
                            SimpleNamespace(word=" phrase.", start=15.12, end=15.86),
                        ],
                    )
                ]
            )
            return segments, SimpleNamespace(language="en")

    adapter = FasterWhisperTranscriber(
        model_factory=lambda *_args, **_kwargs: FakeModel(),
    )
    result = adapter.transcribe(tmp_path / "transcription.wav", "small.en")
    words = result.segments[0].words

    assert [word.text for word in words] == [" A", " complete", " phrase."]
    assert [(word.start, word.end) for word in words] == [
        (14.96, 15.04),
        (15.04, 15.12),
        (15.12, 15.86),
    ]


def test_faster_whisper_adapter_still_rejects_reversed_word_timing(tmp_path: Path) -> None:
    class FakeModel:
        def transcribe(self, _audio_name: str, **_kwargs: object):
            segments = iter(
                [
                    SimpleNamespace(
                        start=1.0,
                        end=2.0,
                        text=" Broken timing.",
                        words=[SimpleNamespace(word=" Broken", start=1.8, end=1.2)],
                    )
                ]
            )
            return segments, SimpleNamespace(language="en")

    adapter = FasterWhisperTranscriber(
        model_factory=lambda *_args, **_kwargs: FakeModel(),
    )

    with pytest.raises(TranscriptionError, match="invalid word timestamps"):
        adapter.transcribe(tmp_path / "transcription.wav", "small.en")


def test_valid_completed_transcription_is_skipped_on_retry(settings) -> None:
    store, project_id, _project_dir = _prepared_project(settings)
    transcriber = FakeTranscriber(_result())
    service = TranscriptionService(store, settings, transcriber=transcriber, runner=_audio_runner([]))

    first = service.transcribe_project(project_id)
    second = service.transcribe_project(project_id)

    assert Stage.TRANSCRIPTION in first.completed_stages
    assert second.status is ProjectStatus.READY
    assert transcriber.calls == 1


def test_no_usable_speech_completes_as_visual_only_and_removes_temporary_audio(settings) -> None:
    store, project_id, project_dir = _prepared_project(settings)
    commands: list[list[str]] = []
    transcriber = NoSpeechTranscriber()
    service = TranscriptionService(store, settings, transcriber=transcriber, runner=_audio_runner(commands))

    project = service.transcribe_project(project_id)
    transcript = TranscriptDocument.model_validate_json(transcript_path(project_dir).read_text(encoding="utf-8"))

    assert project.status is ProjectStatus.READY
    assert Stage.TRANSCRIPTION in project.completed_stages
    assert transcript.model == "none"
    assert transcript.language == "none"
    assert transcript.segments == []
    assert any(warning.startswith("No usable speech was detected") for warning in project.warnings)
    assert transcriber.calls == 1
    assert len(commands) == 1
    assert not temporary_audio_path(project_dir).exists()


def test_no_audio_track_skips_whisper_and_completes_as_visual_only(settings) -> None:
    store, project_id, project_dir = _prepared_project(settings)
    project = store.load(project_id)
    project.source.has_audio = False
    store.save(project)
    commands: list[list[str]] = []
    transcriber = NoSpeechTranscriber()
    service = TranscriptionService(store, settings, transcriber=transcriber, runner=_audio_runner(commands))

    completed = service.transcribe_project(project_id)
    transcript = TranscriptDocument.model_validate_json(transcript_path(project_dir).read_text(encoding="utf-8"))

    assert completed.status is ProjectStatus.READY
    assert transcript.segments == []
    assert commands == []
    assert transcriber.calls == 0
    assert not temporary_audio_path(project_dir).exists()


def test_invalid_word_timestamps_fail_without_removing_temporary_audio(settings) -> None:
    store, project_id, project_dir = _prepared_project(settings)
    invalid_result = TranscriptionResult(
        language="en",
        segments=[
            TranscriptSegment(
                start=1.0,
                end=3.0,
                text="Broken timing.",
                words=[
                    TranscriptWord(text=" Broken", start=1.0, end=1.8),
                    TranscriptWord(text=" timing.", start=1.5, end=3.0),
                ],
            )
        ],
    )
    service = TranscriptionService(
        store,
        settings,
        transcriber=FakeTranscriber(invalid_result),
        runner=_audio_runner([]),
    )

    failed = service.transcribe_project(project_id)

    assert failed.status is ProjectStatus.FAILED
    assert failed.active_stage is Stage.TRANSCRIPTION
    assert failed.error == "Local transcription could not be completed. Check available disk space and retry."
    assert temporary_audio_path(project_dir).exists()
    assert not transcript_path(project_dir).exists()


def test_analyze_endpoint_runs_local_transcription_in_background(settings, monkeypatch) -> None:
    completion = Event()
    store = ProjectStore(settings)
    transcriber = FakeTranscriber(_result(), completed=completion)
    service = TranscriptionService(
        store,
        settings,
        transcriber=transcriber,
        runner=_audio_runner([]),
    )

    class CompletingSelection(SelectionService):
        def __init__(self) -> None:
            pass

        def begin(self, project_id: str):
            project = store.load(project_id)
            project.status = ProjectStatus.ANALYZING
            project.active_stage = Stage.SELECTION
            store.save(project)
            return project, True

        def run_started(self, project_id: str):
            project = store.load(project_id)
            project.completed_stages.extend([Stage.SELECTION, Stage.BOUNDARIES])
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            store.save(project)
            return project

    class CompletingPreview(PreviewService):
        def __init__(self) -> None:
            pass

        def begin(self, project_id: str):
            project = store.load(project_id)
            project.status = ProjectStatus.RENDERING
            project.active_stage = Stage.REFRAMING
            store.save(project)
            return project, True

        def run_started(self, project_id: str):
            project = store.load(project_id)
            project.completed_stages.extend([Stage.REFRAMING, Stage.PREVIEW])
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            store.save(project)
            return project

    def fake_intake(file_object, _original_name, project_dir, _max_upload_bytes):
        (project_dir / "source.mp4").write_bytes(file_object.read())
        return source_info()

    monkeypatch.setattr("resono_clipper.app.intake_video", fake_intake)
    app = create_app(
        settings=settings,
        store=store,
        startup_validator=lambda _settings: None,
        transcription_service=service,
        selection_service=CompletingSelection(),
        preview_service=CompletingPreview(),
        interview_service=ReadyInterviewService(),
    )

    with TestClient(app) as client:
        create_response = client.post(
            "/api/projects",
            files={"video": ("fixture.mp4", b"fixture bytes", "video/mp4")},
        )
        project_id = create_response.json()["id"]
        start_response = client.post(f"/api/projects/{project_id}/analyze")
        assert completion.wait(timeout=1)
        for _ in range(100):
            completed_response = client.get(f"/api/projects/{project_id}")
            if (
                "preview" in completed_response.json()["completed_stages"]
                and completed_response.json()["active_operation"] is None
            ):
                break
            time.sleep(0.01)

    assert start_response.status_code == 202
    assert start_response.json()["active_operation"]["kind"] == "analysis"
    assert start_response.json()["active_operation"]["total_units"] == 3
    assert completed_response.status_code == 200
    assert completed_response.json()["status"] == "review"
    assert "transcription" in completed_response.json()["completed_stages"]
    assert "selection" in completed_response.json()["completed_stages"]
    assert "preview" in completed_response.json()["completed_stages"]
    assert completed_response.json()["active_operation"] is None
