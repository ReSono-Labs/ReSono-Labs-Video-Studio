"""Local FFmpeg preview rendering after Gemini has selected safe clip boundaries."""

from __future__ import annotations

import json
import os
import hashlib
from pathlib import Path
import subprocess
from typing import Callable, Protocol

from .captions import write_ass_captions
from .config import Settings
from .media import scaled_media_work_timeout
from .models import (
    CandidateDecision,
    ClipCandidate,
    EditorialAudioPolicy,
    FramingMode,
    ProjectState,
    ProjectStatus,
    SourceInfo,
    Stage,
    TranscriptWord,
    utc_now,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore
from .reframe import (
    FramingPlan,
    ReframeCancelled,
    analyze_framing,
    framing_windows,
)
from .transcribe import TranscriptionError, load_transcript


PREVIEW_WIDTH = 540
PREVIEW_HEIGHT = 960
EXPORT_WIDTH = 1080
EXPORT_HEIGHT = 1920
PREVIEW_SECONDS_PER_MEDIA_SECOND = 8.0
EXPORT_SECONDS_PER_MEDIA_SECOND = 12.0
MIN_RENDER_TIMEOUT_SECONDS = 120
MEDIA_DURATION_TOLERANCE_SECONDS = 0.10

Runner = Callable[..., subprocess.CompletedProcess[str]]
FramingAnalyzer = Callable[[Path, ClipCandidate, SourceInfo], FramingPlan]


class RenderError(RuntimeError):
    """A safe local preview-rendering error for the one-page interface."""


class PreviewRenderer(Protocol):
    def render(
        self,
        source_path: Path,
        candidate: ClipCandidate,
        plan: FramingPlan,
        subtitle_path: Path,
        output_path: Path,
        log_path: Path,
        has_audio: bool = True,
        audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
        narration_path: Path | None = None,
    ) -> None:
        """Render and validate one preview without a shell."""


def preview_path(project_dir: Path, candidate_id: str) -> Path:
    return project_dir / "previews" / f"{candidate_id}.mp4"


def subtitle_path(project_dir: Path, candidate_id: str) -> Path:
    return project_dir / "subtitles" / f"{candidate_id}.ass"


def render_log_path(project_dir: Path) -> Path:
    return project_dir / "logs" / "render.jsonl"


def export_log_path(project_dir: Path) -> Path:
    return project_dir / "logs" / "export.jsonl"


class FFmpegPreviewRenderer:
    """Direct FFmpeg renderer with atomic preview publication and ffprobe validation."""

    def __init__(self, runner: Runner = subprocess.run) -> None:
        self._runner = runner

    def render(
        self,
        source_path: Path,
        candidate: ClipCandidate,
        plan: FramingPlan,
        subtitle_path: Path,
        output_path: Path,
        log_path: Path,
        has_audio: bool = True,
        audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
        narration_path: Path | None = None,
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = output_path.with_name(f".{output_path.stem}.tmp{output_path.suffix}")
        command = build_preview_command(
            source_path,
            candidate,
            plan,
            subtitle_path,
            temporary_path,
            has_audio=has_audio,
            audio_policy=audio_policy,
            narration_path=narration_path,
        )
        _append_render_log(log_path, {"event": "ffmpeg", "candidate_id": candidate.id, "arguments": command})
        timeout_seconds = render_timeout_seconds(
            candidate.end - candidate.start,
            full_resolution=False,
        )
        try:
            self._runner(command, check=True, capture_output=True, text=True, timeout=timeout_seconds)
            validate_rendered_preview(
                temporary_path,
                runner=self._runner,
                require_audio=narration_path is not None or (has_audio and audio_policy is not EditorialAudioPolicy.NO_AUDIO),
                expected_duration=candidate.end - candidate.start,
            )
            os.replace(temporary_path, output_path)
            _append_render_log(log_path, {"event": "validated", "candidate_id": candidate.id, "output": str(output_path)})
        except FileNotFoundError as error:
            _append_render_log(log_path, {"event": "failure", "candidate_id": candidate.id, "message": "FFmpeg or FFprobe was not found."})
            raise RenderError("FFmpeg or FFprobe is unavailable. Restart the application after installing FFmpeg.") from error
        except subprocess.TimeoutExpired as error:
            _append_render_log(log_path, {"event": "failure", "candidate_id": candidate.id, "message": "Preview rendering timed out."})
            raise RenderError("Preview rendering timed out. Retry the preview.") from error
        except subprocess.CalledProcessError as error:
            _append_render_log(log_path, {"event": "failure", "candidate_id": candidate.id, "message": "FFmpeg rejected the preview render."})
            raise RenderError("Preview rendering failed. Retry the preview.") from error
        except RenderError:
            raise
        finally:
            temporary_path.unlink(missing_ok=True)


class FFmpegFullRenderer:
    """Approved-only full-resolution counterpart to the preview renderer."""

    def __init__(self, runner: Runner = subprocess.run) -> None:
        self._runner = runner

    def render(
        self,
        source_path: Path,
        candidate: ClipCandidate,
        plan: FramingPlan,
        subtitles: Path,
        output: Path,
        log_path: Path,
        has_audio: bool = True,
        audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
        narration_path: Path | None = None,
    ) -> None:
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_name(f".{output.stem}.tmp{output.suffix}")
        command = _build_render_command(
            source_path,
            candidate,
            plan,
            subtitles,
            temporary,
            EXPORT_WIDTH,
            EXPORT_HEIGHT,
            has_audio=has_audio,
            audio_policy=audio_policy,
            narration_path=narration_path,
        )
        _append_render_log(log_path, {"event": "ffmpeg", "candidate_id": candidate.id, "arguments": command})
        timeout_seconds = render_timeout_seconds(
            candidate.end - candidate.start,
            full_resolution=True,
        )
        try:
            self._runner(command, check=True, capture_output=True, text=True, timeout=timeout_seconds)
            _validate_rendered_media(
                temporary,
                EXPORT_WIDTH,
                EXPORT_HEIGHT,
                self._runner,
                require_audio=narration_path is not None or (has_audio and audio_policy is not EditorialAudioPolicy.NO_AUDIO),
                expected_duration=candidate.end - candidate.start,
            )
            os.replace(temporary, output)
            _append_render_log(log_path, {"event": "validated", "candidate_id": candidate.id, "output": str(output)})
        except (FileNotFoundError, subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
            _append_render_log(log_path, {"event": "failure", "candidate_id": candidate.id, "message": "Approved export failed."})
            raise RenderError("Approved clip export failed. Retry the export.") from error
        finally:
            temporary.unlink(missing_ok=True)


def build_preview_command(
    source_path: Path,
    candidate: ClipCandidate,
    plan: FramingPlan,
    subtitle_path: Path,
    output_path: Path,
    has_audio: bool = True,
    audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
    narration_path: Path | None = None,
) -> list[str]:
    """Build an FFmpeg argument array for the two permitted framing modes."""

    return _build_render_command(
        source_path,
        candidate,
        plan,
        subtitle_path,
        output_path,
        PREVIEW_WIDTH,
        PREVIEW_HEIGHT,
        has_audio=has_audio,
        audio_policy=audio_policy,
        narration_path=narration_path,
    )


def render_timeout_seconds(duration_seconds: float, *, full_resolution: bool) -> int:
    """Scale one FFmpeg render unit without imposing a final-output duration rule."""

    return scaled_media_work_timeout(
        duration_seconds,
        seconds_per_media_second=(
            EXPORT_SECONDS_PER_MEDIA_SECOND
            if full_resolution
            else PREVIEW_SECONDS_PER_MEDIA_SECOND
        ),
        minimum_seconds=MIN_RENDER_TIMEOUT_SECONDS,
    )


def _build_render_command(
    source_path: Path,
    candidate: ClipCandidate,
    plan: FramingPlan,
    subtitle_path: Path,
    output_path: Path,
    width: int,
    height: int,
    has_audio: bool = True,
    audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
    narration_path: Path | None = None,
) -> list[str]:

    if candidate.framing_mode != plan.mode:
        raise RenderError("Preview framing state does not match its local framing plan.")
    subtitle_filter_path = _escape_filter_path(subtitle_path)
    time_start = _number(candidate.start)
    time_end = _number(candidate.end)
    captions = f"ass=filename='{subtitle_filter_path}'"
    if plan.mode is FramingMode.TRACKED_CROP:
        if plan.crop_width is None or not plan.scene_crops:
            raise RenderError("The tracked crop plan is incomplete.")
        crop_expression = tracked_crop_expression(plan, candidate.start)
        video_filter = (
            f"[0:v]trim=start={time_start}:end={time_end},setpts=PTS-STARTPTS,"
            f"crop=w={plan.crop_width}:h={plan.source_height}:x='{crop_expression}':y=0,"
            f"scale={width}:{height}:flags=lanczos,{captions}[v]"
        )
    elif plan.mode is FramingMode.FIT_BLUR:
        video_filter = (
            f"[0:v]trim=start={time_start}:end={time_end},setpts=PTS-STARTPTS,split=2[bgsource][fgsource];"
            f"[bgsource]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=20:10[bg];"
            f"[fgsource]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,{captions}[v]"
        )
    else:
        raise RenderError("A preview requires a local framing mode.")
    source_audio_enabled = has_audio and audio_policy is not EditorialAudioPolicy.NO_AUDIO
    output_has_audio = source_audio_enabled or narration_path is not None
    audio_filter = _narrated_audio_filter(time_start, time_end, audio_policy, source_audio_enabled) if narration_path else (
        _audio_filter(time_start, time_end, audio_policy) if output_has_audio else ""
    )
    command = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-v",
        "error",
        "-i",
        str(source_path),
        *(["-i", str(narration_path)] if narration_path else []),
        "-filter_complex",
        f"{video_filter};{audio_filter}" if output_has_audio else video_filter,
        "-map",
        "[v]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    if output_has_audio:
        output_index = command.index("-c:v")
        command[output_index:output_index] = ["-map", "[a]"]
        movflags_index = command.index("-movflags")
        command[movflags_index:movflags_index] = ["-c:a", "aac", "-b:a", "128k"]
    return command


def _audio_filter(time_start: str, time_end: str, policy: EditorialAudioPolicy) -> str:
    """Use only the existing track; the cleanup option is a fixed local filter chain."""

    prefix = f"[0:a]atrim=start={time_start}:end={time_end},asetpts=PTS-STARTPTS"
    if policy is EditorialAudioPolicy.CLEAN_SOURCE_AUDIO:
        return f"{prefix},highpass=f=80,lowpass=f=14000,afftdn=nf=-25,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    return f"{prefix},loudnorm=I=-14:TP=-1.5:LRA=11[a]"


def _narrated_audio_filter(
    time_start: str,
    time_end: str,
    policy: EditorialAudioPolicy,
    source_audio_enabled: bool,
) -> str:
    """Mix only a reviewed narration WAV with the permitted existing source bed."""

    narration = "[1:a]atrim=start=0:end=" + _duration(time_start, time_end) + ",asetpts=PTS-STARTPTS,loudnorm=I=-14:TP=-1.5:LRA=11[narration]"
    if not source_audio_enabled:
        return f"{narration};[narration]anull[a]"
    source_prefix = f"[0:a]atrim=start={time_start}:end={time_end},asetpts=PTS-STARTPTS"
    if policy is EditorialAudioPolicy.CLEAN_SOURCE_AUDIO:
        source_prefix += ",highpass=f=80,lowpass=f=14000,afftdn=nf=-25"
    return (
        f"{source_prefix},volume=0.18[sourcebed];{narration};"
        "[sourcebed][narration]amix=inputs=2:duration=first:dropout_transition=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    )


def _duration(time_start: str, time_end: str) -> str:
    return _number(max(0.01, float(time_end) - float(time_start)))


def tracked_crop_expression(plan: FramingPlan, candidate_start: float) -> str:
    """Return a source-pixel crop expression with linear motion only inside a scene."""

    if not plan.scene_crops:
        raise RenderError("The tracked crop plan has no scene coordinates.")
    per_scene = [
        _scene_expression(scene_crop, candidate_start)
        for scene_crop in plan.scene_crops
    ]
    expression = per_scene[-1][1]
    for scene_crop, scene_expression in reversed(per_scene[:-1]):
        local_end = scene_crop.scene.end - candidate_start
        expression = f"if(lt(t\\,{_number(local_end)})\\,{scene_expression}\\,{expression})"
    return expression


def _scene_expression(scene_crop, candidate_start: float) -> tuple[object, str]:
    keyframes = list(scene_crop.keyframes)
    if not keyframes:
        raise RenderError("A tracked scene has no crop coordinates.")
    relative = [(keyframe.time - candidate_start, keyframe.x) for keyframe in keyframes]
    expression = _number(relative[-1][1])
    for (left_time, left_x), (right_time, right_x) in reversed(list(zip(relative, relative[1:]))):
        if right_time <= left_time:
            continue
        ratio = f"(t-{_number(left_time)})/{_number(right_time - left_time)}"
        interpolated = f"{_number(left_x)}+({_number(right_x - left_x)})*{ratio}"
        expression = f"if(lt(t\\,{_number(right_time)})\\,{interpolated}\\,{expression})"
    return scene_crop, expression


def validate_rendered_preview(
    path: Path,
    runner: Runner = subprocess.run,
    require_audio: bool = True,
    expected_duration: float | None = None,
) -> None:
    """Accept only a completed 540×960 H.264 preview, with AAC when source audio exists."""

    _validate_rendered_media(
        path,
        PREVIEW_WIDTH,
        PREVIEW_HEIGHT,
        runner,
        require_audio=require_audio,
        expected_duration=expected_duration,
    )


def _validate_rendered_media(
    path: Path,
    width: int,
    height: int,
    runner: Runner,
    require_audio: bool = True,
    expected_duration: float | None = None,
) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise RenderError("Preview rendering did not create a usable file.")
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = runner(command, check=True, capture_output=True, text=True, timeout=30)
        streams = json.loads(result.stdout).get("streams", [])
        video = next(stream for stream in streams if stream.get("codec_type") == "video")
        if int(video["width"]) != width or int(video["height"]) != height:
            raise ValueError("wrong dimensions")
        if video.get("codec_name") != "h264":
            raise ValueError("wrong codecs")
        if expected_duration is not None:
            duration = float(json.loads(result.stdout).get("format", {}).get("duration"))
            if abs(duration - expected_duration) > MEDIA_DURATION_TOLERANCE_SECONDS:
                raise ValueError("wrong duration")
        if require_audio:
            audio = next(stream for stream in streams if stream.get("codec_type") == "audio")
            if audio.get("codec_name") != "aac":
                raise ValueError("wrong audio codec")
    except (KeyError, StopIteration, TypeError, ValueError, json.JSONDecodeError) as error:
        raise RenderError("Preview validation failed. Retry the preview.") from error


class PreviewService:
    """Persisted local Stage 4 work, sequentially reusing valid previews after a retry."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        framing_analyzer: FramingAnalyzer = analyze_framing,
        renderer: PreviewRenderer | None = None,
    ) -> None:
        self._store = store
        self._settings = settings
        self._framing_analyzer = framing_analyzer
        self._renderer = renderer or FFmpegPreviewRenderer()

    def begin(self, project_id: str) -> tuple[ProjectState, bool]:
        project = self._store.load(project_id)
        project_dir = self._store.project_dir(project.id)
        if Stage.SELECTION not in project.completed_stages or Stage.BOUNDARIES not in project.completed_stages:
            raise RenderError("Generate Gemini clip suggestions before rendering previews.")
        if self._valid_completed_previews(project, project_dir):
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.error = None
            self._store.save(project)
            return project, False
        for stage in (Stage.REFRAMING, Stage.PREVIEW):
            if stage in project.completed_stages:
                project.completed_stages.remove(stage)
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.REFRAMING
        project.error = None
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str) -> ProjectState:
        try:
            project = self._store.load(project_id)
            project_dir = self._store.project_dir(project.id)
            source_path = _project_source_path(project, project_dir)
            transcript = load_transcript(project_dir)
            words = [word for segment in transcript.segments for word in segment.words]
            pending = [
                candidate
                for candidate in project.candidates
                if not (
                    candidate.preview_path
                    and preview_path(project_dir, candidate.id).is_file()
                    and candidate.framing_mode is not None
                )
            ]
            total_units = sum(
                len(framing_windows(candidate.start, candidate.end)) + 1
                for candidate in pending
            )
            completed_units = 0
            _update_preview_work(
                self._store,
                project_id,
                completed_units=0,
                total_units=max(1, total_units),
                current_unit="Preparing bounded framing work",
            )
            for index, candidate in enumerate(project.candidates):
                output = preview_path(project_dir, candidate.id)
                if candidate.preview_path and output.is_file() and candidate.framing_mode is not None:
                    continue
                if _preview_cancel_requested(self._store, project_id):
                    raise ReframeCancelled("The local preview operation was cancelled.")
                window_count = len(framing_windows(candidate.start, candidate.end))
                if self._framing_analyzer is analyze_framing:
                    plan = analyze_framing(
                        source_path,
                        candidate,
                        project.source,
                        progress=lambda done, total, window, base=completed_units, candidate_id=candidate.id: _update_preview_work(
                            self._store,
                            project_id,
                            completed_units=base + done,
                            total_units=max(1, total_units),
                            current_unit=(
                                f"{candidate_id}: framing window {done}/{total} "
                                f"({window.start:.2f}s–{window.end:.2f}s)"
                            ),
                            candidate_id=candidate_id,
                        ),
                        cancellation_requested=lambda: _preview_cancel_requested(
                            self._store,
                            project_id,
                        ),
                    )
                else:
                    plan = self._framing_analyzer(source_path, candidate, project.source)
                completed_units += window_count
                _update_preview_work(
                    self._store,
                    project_id,
                    completed_units=completed_units,
                    total_units=max(1, total_units),
                    current_unit=f"{candidate.id}: rendering preview",
                    candidate_id=candidate.id,
                )
                candidate = candidate.model_copy(update={"framing_mode": plan.mode})
                project.candidates[index] = candidate
                project.active_stage = Stage.PREVIEW
                _sync_active_operation(project, self._store)
                self._store.save(project)
                captions = subtitle_path(project_dir, candidate.id)
                write_ass_captions(words, candidate.start, candidate.end, captions)
                self._renderer.render(
                    source_path,
                    candidate,
                    plan,
                    captions,
                    output,
                    render_log_path(project_dir),
                    has_audio=project.source.has_audio,
                )
                candidate = candidate.model_copy(update={"preview_path": str(output.relative_to(project_dir))})
                project.candidates[index] = candidate
                _sync_active_operation(project, self._store)
                self._store.save(project)
                completed_units += 1
                _update_preview_work(
                    self._store,
                    project_id,
                    completed_units=completed_units,
                    total_units=max(1, total_units),
                    current_unit=f"{candidate.id}: preview validated",
                    candidate_id=candidate.id,
                )
            if _preview_cancel_requested(self._store, project_id):
                raise ReframeCancelled("The local preview operation was cancelled.")
            for stage in (Stage.REFRAMING, Stage.PREVIEW):
                if stage not in project.completed_stages:
                    project.completed_stages.append(stage)
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.error = None
            self._store.save(project)
            return project
        except (RenderError, TranscriptionError, ReframeCancelled) as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValueError):
            return self._record_failure(project_id, "Preview rendering could not be completed. Retry the preview.")

    @staticmethod
    def _valid_completed_previews(project: ProjectState, project_dir: Path) -> bool:
        if Stage.PREVIEW not in project.completed_stages:
            return False
        return all(
            candidate.preview_path
            and (project_dir / candidate.preview_path).is_file()
            and candidate.framing_mode is not None
            for candidate in project.candidates
        )

    def _record_failure(self, project_id: str, message: str) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.FAILED
        project.active_stage = Stage.PREVIEW
        project.error = message
        self._store.save(project)
        return project


def _preview_cancel_requested(store: ProjectStore, project_id: str) -> bool:
    project = store.load(project_id)
    return bool(
        project.active_operation is not None
        and project.active_operation.cancel_requested
    )


def _sync_active_operation(project: ProjectState, store: ProjectStore) -> None:
    current = store.load(project.id)
    if (
        current.active_operation is not None
        and project.active_operation is not None
        and current.active_operation.id == project.active_operation.id
    ):
        project.active_operation = current.active_operation.model_copy(deep=True)


def _update_preview_work(
    store: ProjectStore,
    project_id: str,
    *,
    completed_units: int,
    total_units: int,
    current_unit: str,
    candidate_id: str | None = None,
) -> None:
    project = store.load(project_id)
    if project.active_operation is None:
        return
    project.active_operation.stage = (
        Stage.PREVIEW if "render" in current_unit or "validated" in current_unit else Stage.REFRAMING
    )
    project.active_operation.completed_units = min(completed_units, total_units)
    project.active_operation.total_units = total_units
    project.active_operation.current_unit = current_unit
    project.active_operation.milestone = current_unit
    project.active_operation.candidate_id = candidate_id
    project.active_operation.heartbeat_at = utc_now()
    store.save(project)


class ExportService:
    """Render only user-kept clips at 1080×1920 and verify the source remains unchanged."""

    def __init__(self, store: ProjectStore, settings: Settings, framing_analyzer: FramingAnalyzer = analyze_framing, renderer: FFmpegFullRenderer | None = None) -> None:
        self._store = store
        self._settings = settings
        self._framing_analyzer = framing_analyzer
        self._renderer = renderer or FFmpegFullRenderer()

    def begin(self, project_id: str) -> tuple[ProjectState, bool]:
        project = self._store.load(project_id)
        if not any(candidate.decision is CandidateDecision.KEEP for candidate in project.candidates):
            raise RenderError("Keep at least one reviewed clip before exporting.")
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.EXPORT
        project.error = None
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str) -> ProjectState:
        try:
            project = self._store.load(project_id)
            project_dir = self._store.project_dir(project.id)
            source = _project_source_path(project, project_dir)
            source_hash = _sha256(source)
            if source_hash != project.source.sha256:
                raise RenderError("The local working source changed unexpectedly. Export was stopped safely.")
            words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
            output_dir = self._settings.output_dir / project.id
            for index, candidate in enumerate(project.candidates):
                if candidate.decision is not CandidateDecision.KEEP:
                    continue
                current = _existing_output(project, candidate, self._settings.output_dir)
                if current is not None:
                    continue
                plan = self._framing_analyzer(source, candidate, project.source)
                candidate = candidate.model_copy(update={"framing_mode": plan.mode})
                project.candidates[index] = candidate
                captions = project_dir / "subtitles" / f"{candidate.id}-export.ass"
                write_ass_captions(words, candidate.start, candidate.end, captions)
                output = _available_output_path(output_dir, candidate.id)
                self._renderer.render(
                    source,
                    candidate,
                    plan,
                    captions,
                    output,
                    export_log_path(project_dir),
                    has_audio=project.source.has_audio,
                )
                candidate = candidate.model_copy(update={"output_path": str(output.relative_to(self._settings.output_dir))})
                project.candidates[index] = candidate
                self._store.save(project)
            if _sha256(source) != project.source.sha256:
                raise RenderError("The local working source changed unexpectedly during export.")
            if Stage.EXPORT not in project.completed_stages:
                project.completed_stages.append(Stage.EXPORT)
            project.status = ProjectStatus.COMPLETE
            project.active_stage = None
            project.error = None
            self._store.save(project)
            return project
        except (RenderError, TranscriptionError) as error:
            return self._record_failure(project_id, str(error))
        except (OSError, ProjectNotFoundError, ProjectStateError, ValueError):
            return self._record_failure(project_id, "Approved clip export could not be completed. Retry the export.")

    def _record_failure(self, project_id: str, message: str) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.FAILED
        project.active_stage = Stage.EXPORT
        project.error = message
        self._store.save(project)
        return project


def _existing_output(project: ProjectState, candidate: ClipCandidate, output_root: Path) -> Path | None:
    if not candidate.output_path:
        return None
    path = (output_root / candidate.output_path).resolve()
    try:
        path.relative_to((output_root / project.id).resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


def _available_output_path(output_dir: Path, candidate_id: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    first = output_dir / f"{candidate_id}.mp4"
    if not first.exists():
        return first
    index = 2
    while True:
        candidate = output_dir / f"{candidate_id}-{index}.mp4"
        if not candidate.exists():
            return candidate
        index += 1


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _project_source_path(project: ProjectState, project_dir: Path) -> Path:
    source_path = (project_dir / project.source.working_path).resolve()
    try:
        source_path.relative_to(project_dir.resolve())
    except ValueError as error:
        raise RenderError("The saved local source path is unsafe.") from error
    if not source_path.is_file():
        raise RenderError("The saved local source video is unavailable.")
    return source_path


def _append_render_log(log_path: Path, record: dict[str, object]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(record, ensure_ascii=False) + "\n")


def _escape_filter_path(path: Path) -> str:
    return str(path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _number(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"
