"""Safe local media intake and FFprobe validation."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable

from .models import SourceInfo


SUPPORTED_SUFFIXES = {".mp4", ".mov", ".mkv"}
COPY_CHUNK_BYTES = 1024 * 1024
MAX_DURATION_SECONDS = 1_800.0
MAX_MEDIA_WORK_TIMEOUT_SECONDS = 21_600


class MediaIntakeError(ValueError):
    """A safe error message suitable for the local interface."""


class UploadTooLargeError(MediaIntakeError):
    """The upload exceeded the configured local intake ceiling."""


Runner = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class ProbedVideo:
    duration_seconds: float
    width: int
    height: int
    fps: float
    has_audio: bool


def scaled_media_work_timeout(
    duration_seconds: float,
    *,
    seconds_per_media_second: float,
    minimum_seconds: int,
    maximum_seconds: int = MAX_MEDIA_WORK_TIMEOUT_SECONDS,
) -> int:
    """Return a bounded work-unit timeout that scales with actual media length."""

    if (
        not math.isfinite(duration_seconds)
        or duration_seconds <= 0
        or not math.isfinite(seconds_per_media_second)
        or seconds_per_media_second <= 0
        or minimum_seconds <= 0
        or maximum_seconds < minimum_seconds
    ):
        raise ValueError("media work timeout inputs are invalid")
    return min(
        maximum_seconds,
        max(minimum_seconds, math.ceil(duration_seconds * seconds_per_media_second)),
    )


def intake_video(
    file_object: BinaryIO,
    original_name: str | None,
    project_dir: Path,
    max_upload_bytes: int,
    runner: Runner = subprocess.run,
) -> SourceInfo:
    """Copy one browser upload, enforce size, and validate it with ffprobe."""

    display_name, suffix = _normalized_name_and_suffix(original_name)
    source_path = project_dir / f"source{suffix}"
    digest = hashlib.sha256()
    copied_bytes = 0

    try:
        with source_path.open("xb") as destination:
            while True:
                chunk = file_object.read(COPY_CHUNK_BYTES)
                if not chunk:
                    break
                if not isinstance(chunk, bytes):
                    raise MediaIntakeError("The uploaded file could not be read safely.")
                copied_bytes += len(chunk)
                if copied_bytes > max_upload_bytes:
                    raise UploadTooLargeError(
                        f"Video is larger than the local upload limit of {_format_bytes(max_upload_bytes)}."
                    )
                destination.write(chunk)
                digest.update(chunk)
    except (OSError, MediaIntakeError):
        source_path.unlink(missing_ok=True)
        raise

    if copied_bytes == 0:
        source_path.unlink(missing_ok=True)
        raise MediaIntakeError("The selected video file is empty.")

    try:
        metadata = probe_video(source_path, runner=runner)
        _validate_metadata(metadata)
    except MediaIntakeError:
        source_path.unlink(missing_ok=True)
        raise

    return SourceInfo(
        original_name=display_name,
        working_path=source_path.name,
        sha256=digest.hexdigest(),
        duration_seconds=metadata.duration_seconds,
        width=metadata.width,
        height=metadata.height,
        fps=metadata.fps,
        has_audio=metadata.has_audio,
    )


def probe_video(path: Path, runner: Runner = subprocess.run) -> ProbedVideo:
    """Read only the video metadata required by the version-1 contract."""

    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate,r_frame_rate",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = runner(command, check=True, capture_output=True, text=True, timeout=20)
    except FileNotFoundError as error:
        raise MediaIntakeError("FFprobe is not available. Start the application after installing FFmpeg.") from error
    except subprocess.TimeoutExpired as error:
        raise MediaIntakeError("Video validation timed out. The file may be unreadable.") from error
    except subprocess.CalledProcessError as error:
        raise MediaIntakeError("The selected file is not a readable video.") from error

    try:
        payload = json.loads(result.stdout)
        streams = payload.get("streams", [])
        video_stream = next(stream for stream in streams if stream.get("codec_type") == "video")
        duration = float(payload["format"]["duration"])
        width = int(video_stream["width"])
        height = int(video_stream["height"])
        fps = _parse_frame_rate(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate"))
    except (KeyError, StopIteration, TypeError, ValueError, json.JSONDecodeError) as error:
        raise MediaIntakeError("The selected file does not contain usable video metadata.") from error

    has_audio = any(stream.get("codec_type") == "audio" for stream in streams)
    return ProbedVideo(
        duration_seconds=duration,
        width=width,
        height=height,
        fps=fps,
        has_audio=has_audio,
    )


def _validate_metadata(metadata: ProbedVideo) -> None:
    if metadata.duration_seconds <= 0 or metadata.duration_seconds > MAX_DURATION_SECONDS:
        raise MediaIntakeError("Video length must be greater than 0 seconds and no more than 30 minutes.")
    if metadata.width <= 0 or metadata.height <= 0 or metadata.fps <= 0:
        raise MediaIntakeError("Video must have valid dimensions and frame rate.")


def _normalized_name_and_suffix(original_name: str | None) -> tuple[str, str]:
    raw_name = Path(original_name or "video.mp4").name
    display_name = "".join(character for character in raw_name if character.isprintable()).strip() or "video.mp4"
    suffix = Path(display_name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        allowed = ", ".join(sorted(SUPPORTED_SUFFIXES))
        raise MediaIntakeError(f"Use a supported video file: {allowed}.")
    return display_name[:255], suffix


def _parse_frame_rate(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        numerator, denominator = value.split("/", maxsplit=1)
        denominator_number = float(denominator)
        if denominator_number == 0:
            return 0.0
        return float(numerator) / denominator_number
    except (AttributeError, ValueError, ZeroDivisionError):
        return 0.0


def _format_bytes(value: int) -> str:
    return f"{value / (1024 * 1024 * 1024):.1f} GiB"
