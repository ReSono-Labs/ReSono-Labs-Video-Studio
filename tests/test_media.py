from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import pytest

from resono_clipper.media import (
    MediaIntakeError,
    UploadTooLargeError,
    intake_video,
    scaled_media_work_timeout,
)


def _runner(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
    payload = {
        "format": {"duration": "61.0"},
        "streams": [
            {"codec_type": "video", "width": 1280, "height": 720, "avg_frame_rate": "30000/1001"},
            {"codec_type": "audio"},
        ],
    }
    return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload), stderr="")


def test_intake_copies_hashes_and_probes_valid_video(tmp_path: Path) -> None:
    source_bytes = b"safe fixture bytes"

    source = intake_video(io.BytesIO(source_bytes), "sample.MP4", tmp_path, 1024, runner=_runner)

    assert source.original_name == "sample.MP4"
    assert source.working_path == "source.mp4"
    assert source.duration_seconds == 61.0
    assert source.has_audio is True
    assert (tmp_path / "source.mp4").read_bytes() == source_bytes
    assert len(source.sha256) == 64


def test_intake_rejects_oversize_upload_and_removes_partial_copy(tmp_path: Path) -> None:
    with pytest.raises(UploadTooLargeError):
        intake_video(io.BytesIO(b"abcd"), "sample.mp4", tmp_path, 3, runner=_runner)

    assert not (tmp_path / "source.mp4").exists()


def test_intake_accepts_video_without_audio_as_a_visual_only_source(tmp_path: Path) -> None:
    def no_audio_runner(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        payload = {
            "format": {"duration": "61.0"},
            "streams": [{"codec_type": "video", "width": 1280, "height": 720, "avg_frame_rate": "30/1"}],
        }
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload), stderr="")

    source = intake_video(io.BytesIO(b"fixture"), "sample.mov", tmp_path, 1024, runner=no_audio_runner)

    assert source.has_audio is False
    assert (tmp_path / "source.mov").read_bytes() == b"fixture"


def test_intake_accepts_positive_duration_under_one_minute(tmp_path: Path) -> None:
    def short_runner(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        payload = {
            "format": {"duration": "0.25"},
            "streams": [
                {"codec_type": "video", "width": 1280, "height": 720, "avg_frame_rate": "30/1"},
                {"codec_type": "audio"},
            ],
        }
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload), stderr="")

    source = intake_video(io.BytesIO(b"fixture"), "sample.mkv", tmp_path, 1024, runner=short_runner)

    assert source.duration_seconds == 0.25
    assert (tmp_path / "source.mkv").read_bytes() == b"fixture"


@pytest.mark.parametrize("duration", ["0", "-0.1", "1800.1"])
def test_intake_rejects_nonpositive_or_over_maximum_duration(tmp_path: Path, duration: str) -> None:
    def out_of_range_runner(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        payload = {
            "format": {"duration": duration},
            "streams": [
                {"codec_type": "video", "width": 1280, "height": 720, "avg_frame_rate": "30/1"},
                {"codec_type": "audio"},
            ],
        }
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload), stderr="")

    with pytest.raises(MediaIntakeError, match="greater than 0 seconds and no more than 30 minutes"):
        intake_video(io.BytesIO(b"fixture"), "sample.mkv", tmp_path, 1024, runner=out_of_range_runner)

    assert not (tmp_path / "source.mkv").exists()


def test_intake_rejects_unreadable_media(tmp_path: Path) -> None:
    def bad_runner(*args, **_kwargs) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, args[0], stderr="invalid data")

    with pytest.raises(MediaIntakeError, match="not a readable video"):
        intake_video(io.BytesIO(b"fixture"), "sample.mp4", tmp_path, 1024, runner=bad_runner)

    assert not (tmp_path / "source.mp4").exists()


def test_media_work_timeout_scales_with_duration_but_keeps_a_hard_unit_ceiling() -> None:
    assert scaled_media_work_timeout(
        5,
        seconds_per_media_second=8,
        minimum_seconds=120,
    ) == 120
    assert scaled_media_work_timeout(
        130,
        seconds_per_media_second=8,
        minimum_seconds=120,
    ) == 1_040
    assert scaled_media_work_timeout(
        1_800,
        seconds_per_media_second=20,
        minimum_seconds=120,
    ) == 21_600
    with pytest.raises(ValueError, match="invalid"):
        scaled_media_work_timeout(
            float("inf"),
            seconds_per_media_second=8,
            minimum_seconds=120,
        )
