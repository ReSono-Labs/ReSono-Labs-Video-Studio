from __future__ import annotations

import json
from pathlib import Path
import subprocess
import time
import hashlib

import pytest
from fastapi.testclient import TestClient

from resono_clipper.captions import group_caption_phrases, write_ass_captions
from resono_clipper.app import create_app
from resono_clipper.models import (
    CandidateUpdate,
    CandidateDecision,
    ClipCandidate,
    EditorialIndex,
    FramingMode,
    ProjectStatus,
    ScoreDimensions,
    Stage,
    TranscriptDocument,
    TranscriptSegment,
    TranscriptWord,
)
from resono_clipper.projects import ProjectStore, write_json_atomic
from resono_clipper.reframe import (
    CropKeyframe,
    FaceBox,
    FaceSample,
    FramingPlan,
    ReframeCancelled,
    Scene,
    SceneCrop,
    analyze_framing,
    framing_windows,
)
from resono_clipper.render import (
    ExportService,
    FFmpegFullRenderer,
    FFmpegPreviewRenderer,
    PreviewService,
    RenderError,
    build_preview_command,
    preview_path,
    render_timeout_seconds,
    subtitle_path,
    tracked_crop_expression,
)
from resono_clipper.review import CandidateReviewService, ReviewError
from resono_clipper.transcribe import transcript_path

from .conftest import ReadyInterviewService, project_state, source_info


def _candidate(mode: FramingMode | None = None) -> ClipCandidate:
    return ClipCandidate(
        id="clip-01",
        coarse_start=0.0,
        coarse_end=3.0,
        start=0.0,
        end=3.0,
        title="A useful explanation",
        reason="The fixture reaches a complete point.",
        transcript="Hello world.",
        scores=ScoreDimensions(
            hook=4,
            self_contained=4,
            value=4,
            ending=4,
            energy=4,
            visual_interest=4,
            request_fit=4,
            overall=4.0,
        ),
        framing_mode=mode,
    )


def _source():
    source = source_info()
    source.width = 1280
    source.height = 720
    return source


class _FakeFaceDetector:
    def detect_rgb(self, _frame: object):
        return []


def test_dominant_face_uses_smoothed_crop_and_resets_at_scene_cut() -> None:
    scenes = [Scene(0.0, 1.0), Scene(1.0, 2.0)]

    def sampler(_path: Path, scene: Scene, _detector: object) -> list[FaceSample]:
        center = 640.0 if scene.start == 0.0 else 1040.0
        return [
            FaceSample(time=scene.start, faces=(FaceBox(center - 40, 100, 80, 100, 0.9),)),
            FaceSample(time=scene.start + 0.25, faces=(FaceBox(center - 30, 100, 80, 100, 0.9),)),
            FaceSample(time=scene.start + 0.5, faces=(FaceBox(center - 35, 100, 80, 100, 0.9),)),
            FaceSample(time=scene.start + 0.75, faces=(FaceBox(center - 38, 100, 80, 100, 0.9),)),
        ]

    plan = analyze_framing(
        Path("fixture.mp4"),
        _candidate(),
        _source(),
        scene_detector=lambda _path, _start, _end: scenes,
        frame_sampler=sampler,
        face_detector=_FakeFaceDetector(),
    )

    assert plan.mode is FramingMode.TRACKED_CROP
    assert plan.crop_width == 405
    assert len(plan.scene_crops) == 2
    assert plan.scene_crops[0].keyframes[-1].x < plan.scene_crops[1].keyframes[0].x
    assert all(0 <= keyframe.x <= 1280 - 405 for crop in plan.scene_crops for keyframe in crop.keyframes)


def test_safe_zone_suppresses_small_face_jitter() -> None:
    samples = [
        FaceSample(time=0.0, faces=(FaceBox(600, 100, 80, 100, 0.9),)),
        FaceSample(time=0.25, faces=(FaceBox(610, 100, 80, 100, 0.9),)),
        FaceSample(time=0.5, faces=(FaceBox(605, 100, 80, 100, 0.9),)),
        FaceSample(time=0.75, faces=(FaceBox(612, 100, 80, 100, 0.9),)),
    ]
    plan = analyze_framing(
        Path("fixture.mp4"),
        _candidate(),
        _source(),
        scene_detector=lambda _path, _start, _end: [Scene(0.0, 1.0)],
        frame_sampler=lambda _path, _scene, _detector: samples,
        face_detector=_FakeFaceDetector(),
    )

    positions = [keyframe.x for keyframe in plan.scene_crops[0].keyframes]
    assert plan.mode is FramingMode.TRACKED_CROP
    assert len(set(positions)) == 1


def test_multiple_or_unreliable_faces_use_blurred_fit() -> None:
    multiple = [
        FaceSample(
            time=index / 4,
            faces=(FaceBox(300, 100, 80, 100, 0.9), FaceBox(800, 100, 80, 100, 0.9)),
        )
        for index in range(4)
    ]
    jump = [
        FaceSample(time=0.0, faces=(FaceBox(100, 100, 80, 100, 0.9),)),
        FaceSample(time=0.25, faces=(FaceBox(800, 100, 80, 100, 0.9),)),
        FaceSample(time=0.5, faces=(FaceBox(805, 100, 80, 100, 0.9),)),
        FaceSample(time=0.75, faces=(FaceBox(810, 100, 80, 100, 0.9),)),
    ]
    for samples in (multiple, jump):
        plan = analyze_framing(
            Path("fixture.mp4"),
            _candidate(),
            _source(),
            scene_detector=lambda _path, _start, _end: [Scene(0.0, 1.0)],
            frame_sampler=lambda _path, _scene, _detector, samples=samples: samples,
            face_detector=_FakeFaceDetector(),
        )
        assert plan.mode is FramingMode.FIT_BLUR


def test_long_framing_is_split_into_observable_bounded_windows() -> None:
    candidate = _candidate().model_copy(update={"coarse_end": 130.0, "end": 130.0})
    source = _source()
    source.duration_seconds = 130
    detector_calls: list[tuple[float, float]] = []
    progress: list[tuple[int, int, float, float]] = []

    def scenes(_path: Path, start: float, end: float) -> list[Scene]:
        detector_calls.append((start, end))
        return [Scene(start, end)]

    def samples(_path: Path, scene: Scene, _detector: object) -> list[FaceSample]:
        return [
            FaceSample(
                time=scene.start + index * (scene.end - scene.start) / 4,
                faces=(FaceBox(600, 100, 80, 100, 0.9),),
            )
            for index in range(4)
        ]

    plan = analyze_framing(
        Path("fixture.mp4"),
        candidate,
        source,
        scene_detector=scenes,
        frame_sampler=samples,
        face_detector=_FakeFaceDetector(),
        progress=lambda done, total, window: progress.append(
            (done, total, window.start, window.end)
        ),
    )

    assert plan.mode is FramingMode.TRACKED_CROP
    assert detector_calls == [
        (0.0, 30.0),
        (30.0, 60.0),
        (60.0, 90.0),
        (90.0, 120.0),
        (120.0, 130.0),
    ]
    assert progress[-1] == (5, 5, 120.0, 130.0)
    assert framing_windows(0, 130) == [
        Scene(0.0, 30.0),
        Scene(30.0, 60.0),
        Scene(60.0, 90.0),
        Scene(90.0, 120.0),
        Scene(120.0, 130.0),
    ]


def test_framing_cancel_stops_before_the_next_bounded_window() -> None:
    candidate = _candidate().model_copy(update={"coarse_end": 65.0, "end": 65.0})
    source = _source()
    source.duration_seconds = 65
    cancelled = False
    calls: list[tuple[float, float]] = []

    def scenes(_path: Path, start: float, end: float) -> list[Scene]:
        calls.append((start, end))
        return [Scene(start, end)]

    def samples(_path: Path, scene: Scene, _detector: object) -> list[FaceSample]:
        return [
            FaceSample(
                time=scene.start + index * (scene.end - scene.start) / 4,
                faces=(FaceBox(600, 100, 80, 100, 0.9),),
            )
            for index in range(4)
        ]

    def progress(_done: int, _total: int, _window: Scene) -> None:
        nonlocal cancelled
        cancelled = True

    with pytest.raises(ReframeCancelled, match="cancelled"):
        analyze_framing(
            Path("fixture.mp4"),
            candidate,
            source,
            scene_detector=scenes,
            frame_sampler=samples,
            face_detector=_FakeFaceDetector(),
            progress=progress,
            cancellation_requested=lambda: cancelled,
        )

    assert calls == [(0.0, 30.0)]


def test_caption_grouping_breaks_for_punctuation_pause_length_and_escapes(tmp_path: Path) -> None:
    words = [
        TranscriptWord(text=" One", start=0.0, end=0.2),
        TranscriptWord(text=" two", start=0.2, end=0.4),
        TranscriptWord(text=" done.", start=0.4, end=0.6),
        TranscriptWord(text=" {three}\\", start=1.1, end=1.3),
        TranscriptWord(text=" four", start=1.3, end=1.5),
        TranscriptWord(text=" five", start=1.5, end=1.7),
        TranscriptWord(text=" six", start=1.7, end=1.9),
        TranscriptWord(text=" seven", start=1.9, end=2.1),
        TranscriptWord(text=" eight", start=2.1, end=2.3),
        TranscriptWord(text=" nine", start=2.3, end=2.5),
        TranscriptWord(text=" ten", start=2.5, end=2.7),
    ]
    phrases = group_caption_phrases(words)
    output = tmp_path / "captions.ass"
    write_ass_captions(words, 0.0, 3.0, output)
    content = output.read_text(encoding="utf-8")

    assert [len(phrase.words) for phrase in phrases] == [3, 7, 1]
    assert "DejaVu Sans" in content
    assert "&H00D4FF" in content
    assert "\\{three\\}" in content
    assert "\\\\" in content
    assert "\\N" in content


def _tracked_plan() -> FramingPlan:
    return FramingPlan(
        mode=FramingMode.TRACKED_CROP,
        source_width=640,
        source_height=360,
        crop_width=202,
        scene_crops=(
            SceneCrop(Scene(0.0, 1.5), (CropKeyframe(0.0, 100.0), CropKeyframe(1.5, 150.0))),
            SceneCrop(Scene(1.5, 3.0), (CropKeyframe(1.5, 250.0), CropKeyframe(3.0, 200.0))),
        ),
    )


def test_preview_command_uses_argument_array_loudness_and_both_framing_modes(tmp_path: Path) -> None:
    candidate = _candidate(FramingMode.TRACKED_CROP)
    command = build_preview_command(
        tmp_path / "source.mp4", candidate, _tracked_plan(), tmp_path / "captions.ass", tmp_path / "preview.mp4"
    )
    filter_graph = command[command.index("-filter_complex") + 1]

    assert command[0] == "ffmpeg"
    assert "loudnorm=I=-14:TP=-1.5" in filter_graph
    assert "crop=w=202:h=360" in filter_graph
    assert "ass=filename=" in filter_graph
    assert "if(lt(t\\,1.5)" in tracked_crop_expression(_tracked_plan(), 0.0)

    fallback = FramingPlan(mode=FramingMode.FIT_BLUR, source_width=640, source_height=360)
    fallback_command = build_preview_command(
        tmp_path / "source.mp4",
        _candidate(FramingMode.FIT_BLUR),
        fallback,
        tmp_path / "captions.ass",
        tmp_path / "preview.mp4",
    )
    assert "boxblur=20:10" in fallback_command[fallback_command.index("-filter_complex") + 1]

    silent_command = build_preview_command(
        tmp_path / "source.mp4",
        _candidate(FramingMode.FIT_BLUR),
        fallback,
        tmp_path / "captions.ass",
        tmp_path / "preview.mp4",
        has_audio=False,
    )
    silent_filter_graph = silent_command[silent_command.index("-filter_complex") + 1]
    assert "[0:a]" not in silent_filter_graph
    assert "[a]" not in silent_command
    assert "-c:a" not in silent_command


def test_renderer_publishes_only_validated_preview_with_no_shell(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    captions = tmp_path / "captions.ass"
    captions.write_text("[Script Info]\n", encoding="utf-8")
    output = tmp_path / "preview.mp4"
    commands: list[list[str]] = []

    def runner(command, *_args, **_kwargs):
        commands.append(command)
        if command[0] == "ffmpeg":
            Path(command[-1]).write_bytes(b"rendered")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                {
                    "format": {"duration": "3.0"},
                    "streams": [
                        {"codec_type": "video", "codec_name": "h264", "width": 540, "height": 960},
                        {"codec_type": "audio", "codec_name": "aac"},
                    ]
                }
            ),
            stderr="",
        )

    FFmpegPreviewRenderer(runner=runner).render(
        source,
        _candidate(FramingMode.FIT_BLUR),
        FramingPlan(mode=FramingMode.FIT_BLUR, source_width=640, source_height=360),
        captions,
        output,
        tmp_path / "render.jsonl",
    )

    assert output.read_bytes() == b"rendered"
    assert [command[0] for command in commands] == ["ffmpeg", "ffprobe"]
    assert not (tmp_path / ".preview.tmp.mp4").exists()


def test_long_healthy_render_gets_work_scaled_time_and_stalled_unit_cleans_temporary_output(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    captions = tmp_path / "captions.ass"
    captions.write_text("[Script Info]\n", encoding="utf-8")
    output = tmp_path / "preview.mp4"
    candidate = _candidate(FramingMode.FIT_BLUR).model_copy(
        update={"coarse_end": 130.0, "end": 130.0}
    )
    observed_timeouts: list[int] = []

    def healthy_runner(command, *_args, **kwargs):
        observed_timeouts.append(kwargs["timeout"])
        if command[0] == "ffmpeg":
            Path(command[-1]).write_bytes(b"rendered")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                {
                    "format": {"duration": "130.0"},
                    "streams": [
                        {"codec_type": "video", "codec_name": "h264", "width": 540, "height": 960},
                        {"codec_type": "audio", "codec_name": "aac"},
                    ]
                }
            ),
            stderr="",
        )

    FFmpegPreviewRenderer(runner=healthy_runner).render(
        source,
        candidate,
        FramingPlan(mode=FramingMode.FIT_BLUR, source_width=640, source_height=360),
        captions,
        output,
        tmp_path / "render.jsonl",
    )

    assert output.read_bytes() == b"rendered"
    assert observed_timeouts[0] == 1_040
    assert observed_timeouts[0] > 900
    assert render_timeout_seconds(130, full_resolution=True) == 1_560

    stalled_output = tmp_path / "stalled.mp4"

    def stalled_runner(command, *_args, **kwargs):
        Path(command[-1]).write_bytes(b"partial")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    with pytest.raises(RenderError, match="timed out"):
        FFmpegPreviewRenderer(runner=stalled_runner).render(
            source,
            candidate,
            FramingPlan(mode=FramingMode.FIT_BLUR, source_width=640, source_height=360),
            captions,
            stalled_output,
            tmp_path / "render.jsonl",
        )
    assert not stalled_output.exists()
    assert not (tmp_path / ".stalled.tmp.mp4").exists()


def test_renderer_rejects_wrong_output_duration_before_atomic_publication(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    captions = tmp_path / "captions.ass"
    captions.write_text("[Script Info]\n", encoding="utf-8")
    output = tmp_path / "preview.mp4"

    def runner(command, *_args, **_kwargs):
        if command[0] == "ffmpeg":
            Path(command[-1]).write_bytes(b"wrong-duration")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                {
                    "format": {"duration": "2.5"},
                    "streams": [
                        {"codec_type": "video", "codec_name": "h264", "width": 540, "height": 960},
                        {"codec_type": "audio", "codec_name": "aac"},
                    ],
                }
            ),
            stderr="",
        )

    with pytest.raises(RenderError, match="validation failed"):
        FFmpegPreviewRenderer(runner=runner).render(
            source,
            _candidate(FramingMode.FIT_BLUR),
            FramingPlan(mode=FramingMode.FIT_BLUR, source_width=640, source_height=360),
            captions,
            output,
            tmp_path / "render.jsonl",
        )

    assert not output.exists()
    assert not (tmp_path / ".preview.tmp.mp4").exists()


@pytest.mark.parametrize("mode", [FramingMode.TRACKED_CROP, FramingMode.FIT_BLUR])
def test_small_actual_fixture_renders_for_tracked_and_fallback_framing(tmp_path: Path, mode: FramingMode) -> None:
    source = tmp_path / "source.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    captions = tmp_path / "captions.ass"
    write_ass_captions(
        [TranscriptWord(text=" A", start=0.0, end=0.5), TranscriptWord(text=" fixture.", start=0.5, end=1.0)],
        0.0,
        2.0,
        captions,
    )
    plan = _tracked_plan() if mode is FramingMode.TRACKED_CROP else FramingPlan(
        mode=FramingMode.FIT_BLUR,
        source_width=640,
        source_height=360,
    )
    candidate = _candidate(mode).model_copy(update={"end": 2.0, "coarse_end": 2.0})
    output = tmp_path / f"{mode.value}.mp4"

    FFmpegPreviewRenderer().render(source, candidate, plan, captions, output, tmp_path / "render.jsonl")

    assert output.is_file()
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height",
            "-of",
            "json",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    assert {stream["codec_type"] for stream in streams} == {"video", "audio"}
    assert next(stream for stream in streams if stream["codec_type"] == "video")["width"] == 540


def test_preview_service_persists_framing_and_preview_from_selected_candidate(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.candidates = [_candidate()]
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION, Stage.SELECTION, Stage.BOUNDARIES]
    store.save(project)
    transcript = TranscriptDocument(
        model="small.en",
        language="en",
        duration_seconds=61.0,
        segments=[
            TranscriptSegment(
                start=0.0,
                end=3.0,
                text="Hello world.",
                words=[
                    TranscriptWord(text=" Hello", start=0.0, end=1.0),
                    TranscriptWord(text=" world.", start=1.0, end=2.0),
                ],
            )
        ],
    )
    write_json_atomic(transcript_path(project_dir), transcript.model_dump(mode="json"))

    class FakeRenderer:
        def render(self, _source, _candidate, _plan, _subtitles, output, _log, has_audio=True):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"preview")

    plan = FramingPlan(mode=FramingMode.FIT_BLUR, source_width=1280, source_height=720)
    service = PreviewService(store, settings, framing_analyzer=lambda _source, _candidate, _info: plan, renderer=FakeRenderer())

    started, should_run = service.begin(project_id)
    completed = service.run_started(project_id)

    assert started.status is ProjectStatus.RENDERING
    assert should_run is True
    assert completed.status is ProjectStatus.REVIEW
    assert completed.active_stage is None
    assert completed.candidates[0].framing_mode is FramingMode.FIT_BLUR
    assert completed.candidates[0].preview_path == "previews/clip-01.mp4"
    assert preview_path(project_dir, "clip-01").read_bytes() == b"preview"
    assert subtitle_path(project_dir, "clip-01").is_file()
    assert Stage.REFRAMING in completed.completed_stages
    assert Stage.PREVIEW in completed.completed_stages


def test_preview_retry_resumes_after_the_last_valid_candidate_artifact(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    first = _candidate(FramingMode.FIT_BLUR).model_copy(
        update={"preview_path": "previews/clip-01.mp4"}
    )
    second = _candidate().model_copy(update={"id": "clip-02"})
    project = project_state(project_id)
    project.candidates = [first, second]
    project.completed_stages = [
        Stage.INTAKE,
        Stage.TRANSCRIPTION,
        Stage.SELECTION,
        Stage.BOUNDARIES,
    ]
    store.save(project)
    preview_path(project_dir, first.id).write_bytes(b"preserved preview")
    write_json_atomic(
        transcript_path(project_dir),
        TranscriptDocument(
            model="none",
            language="none",
            duration_seconds=61,
            segments=[],
        ).model_dump(mode="json"),
    )
    framed: list[str] = []
    rendered: list[str] = []

    class FakeRenderer:
        def render(self, _source, candidate, _plan, _subtitles, output, _log, has_audio=True):
            rendered.append(candidate.id)
            output.write_bytes(b"new preview")

    def framing(_source, candidate, _info):
        framed.append(candidate.id)
        return FramingPlan(FramingMode.FIT_BLUR, 1280, 720)

    service = PreviewService(
        store,
        settings,
        framing_analyzer=framing,
        renderer=FakeRenderer(),
    )
    service.begin(project_id)
    completed = service.run_started(project_id)

    assert completed.status is ProjectStatus.REVIEW
    assert framed == ["clip-02"]
    assert rendered == ["clip-02"]
    assert preview_path(project_dir, first.id).read_bytes() == b"preserved preview"
    assert preview_path(project_dir, second.id).read_bytes() == b"new preview"


def test_analyze_endpoint_runs_pending_local_preview_after_selection(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.candidates = [_candidate()]
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION, Stage.SELECTION, Stage.BOUNDARIES]
    store.save(project)
    transcript = TranscriptDocument(
        model="small.en",
        language="en",
        duration_seconds=61.0,
        segments=[
            TranscriptSegment(
                start=0.0,
                end=3.0,
                text="Hello world.",
                words=[
                    TranscriptWord(text=" Hello", start=0.0, end=1.0),
                    TranscriptWord(text=" world.", start=1.0, end=2.0),
                ],
            )
        ],
    )
    write_json_atomic(transcript_path(project_dir), transcript.model_dump(mode="json"))

    class FakeRenderer:
        def render(self, _source, _candidate, _plan, _subtitles, output, _log, has_audio=True):
            output.write_bytes(b"preview")

    preview_service = PreviewService(
        store,
        settings,
        framing_analyzer=lambda _source, _candidate, _info: FramingPlan(
            mode=FramingMode.FIT_BLUR, source_width=1280, source_height=720
        ),
        renderer=FakeRenderer(),
    )
    app = create_app(
        settings=settings,
        store=store,
        startup_validator=lambda _settings: None,
        preview_service=preview_service,
        interview_service=ReadyInterviewService(),
    )

    with TestClient(app) as client:
        response = client.post(f"/api/projects/{project_id}/analyze")
        for _ in range(100):
            current = client.get(f"/api/projects/{project_id}").json()
            if current["status"] == "review":
                break
            time.sleep(0.01)

    assert response.status_code == 202
    assert current["status"] == "review"
    assert "preview" in current["completed_stages"]
    assert current["candidates"][0]["preview_path"] == "previews/clip-01.mp4"


def _long_transcript() -> TranscriptDocument:
    words = [TranscriptWord(text=f" word{index}", start=float(index), end=float(index) + 0.5) for index in range(25)]
    return TranscriptDocument(
        model="small.en",
        language="en",
        duration_seconds=61.0,
        segments=[TranscriptSegment(start=0.0, end=24.5, text="Words.", words=words)],
    )


def test_review_snaps_boundaries_and_invalidates_only_its_preview(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    candidate = _candidate(FramingMode.FIT_BLUR).model_copy(update={"end": 22.5, "coarse_end": 22.5, "preview_path": "previews/clip-01.mp4"})
    project.candidates = [candidate]
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION, Stage.SELECTION, Stage.BOUNDARIES, Stage.REFRAMING, Stage.PREVIEW]
    store.save(project)
    preview_path(project_dir, "clip-01").write_bytes(b"old preview")
    write_json_atomic(transcript_path(project_dir), _long_transcript().model_dump(mode="json"))

    updated, changed = CandidateReviewService(store).update(project_id, "clip-01", CandidateUpdate(start=1.3, end=21.7))

    assert changed is True
    assert updated.candidates[0].start == 1.0
    assert updated.candidates[0].end == 21.5
    assert updated.candidates[0].preview_path is None
    assert updated.candidates[0].framing_mode is None
    assert not preview_path(project_dir, "clip-01").exists()
    assert Stage.PREVIEW not in updated.completed_stages


@pytest.mark.parametrize("end", [5.0, 19.0, 65.0])
def test_visual_review_boundary_duration_is_not_globally_capped(settings, end: float) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.source.duration_seconds = 80
    project.candidates = [
        _candidate(FramingMode.FIT_BLUR).model_copy(
            update={
                "end": 40.0,
                "coarse_end": 40.0,
                "preview_path": "previews/clip-01.mp4",
            }
        )
    ]
    store.save(project)
    write_json_atomic(
        transcript_path(project_dir),
        TranscriptDocument(
            model="visual-only",
            language="und",
            duration_seconds=80,
            segments=[],
        ).model_dump(mode="json"),
    )

    updated, changed = CandidateReviewService(store).update(
        project_id,
        "clip-01",
        CandidateUpdate(start=0.0, end=end),
    )

    assert changed is True
    assert updated.candidates[0].start == 0.0
    assert updated.candidates[0].end == end


def test_review_rejects_boundary_change_after_editorial_history_begins(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.candidates = [_candidate(FramingMode.FIT_BLUR).model_copy(update={"end": 22.0, "coarse_end": 22.0})]
    project.editorial = EditorialIndex(selected_candidate_ids=["clip-01"])
    store.save(project)

    with pytest.raises(ReviewError, match="timestamped editorial notes"):
        CandidateReviewService(store).update(project_id, "clip-01", CandidateUpdate(start=1.0, end=21.0))

    assert store.load(project_id).candidates[0].start == 0.0
    assert store.load(project_id).candidates[0].end == 22.0


def test_export_service_renders_only_kept_and_uses_a_non_overwriting_path(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    source = project_dir / "source.mp4"
    source.write_bytes(b"source that must remain unchanged")
    project = project_state(project_id)
    project.source.sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    kept = _candidate(FramingMode.FIT_BLUR).model_copy(update={"end": 22.0, "coarse_end": 22.0, "decision": CandidateDecision.KEEP})
    rejected = _candidate(FramingMode.FIT_BLUR).model_copy(update={"id": "clip-02", "end": 22.0, "coarse_end": 22.0, "decision": CandidateDecision.REJECT})
    project.candidates = [kept, rejected]
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION, Stage.SELECTION, Stage.BOUNDARIES, Stage.REFRAMING, Stage.PREVIEW]
    store.save(project)
    write_json_atomic(transcript_path(project_dir), _long_transcript().model_dump(mode="json"))
    existing = settings.output_dir / project_id / "clip-01.mp4"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"do not overwrite")

    calls: list[str] = []
    class FakeFullRenderer:
        def render(self, _source, candidate, _plan, _subtitles, output, _log, has_audio=True):
            calls.append(candidate.id)
            output.write_bytes(b"approved")

    service = ExportService(
        store,
        settings,
        framing_analyzer=lambda _source, _candidate, _info: FramingPlan(FramingMode.FIT_BLUR, 1280, 720),
        renderer=FakeFullRenderer(),
    )
    service.begin(project_id)
    completed = service.run_started(project_id)

    assert completed.status is ProjectStatus.COMPLETE
    assert calls == ["clip-01"]
    assert existing.read_bytes() == b"do not overwrite"
    assert source.read_bytes() == b"source that must remain unchanged"
    assert (settings.output_dir / project_id / "clip-01-2.mp4").read_bytes() == b"approved"
    assert completed.candidates[0].output_path == f"{project_id}/clip-01-2.mp4"
    assert completed.candidates[1].output_path is None
