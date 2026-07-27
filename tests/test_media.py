from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import pytest

from resono_clipper.media import MediaIntakeError, UploadTooLargeError, intake_video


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


def test_intake_rejects_out_of_range_duration(tmp_path: Path) -> None:
    def short_runner(*_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        payload = {
            "format": {"duration": "59.9"},
            "streams": [
                {"codec_type": "video", "width": 1280, "height": 720, "avg_frame_rate": "30/1"},
                {"codec_type": "audio"},
            ],
        }
        return subprocess.CompletedProcess([], 0, stdout=json.dumps(payload), stderr="")

    with pytest.raises(MediaIntakeError, match="between 1 minute and 30 minutes"):
        intake_video(io.BytesIO(b"fixture"), "sample.mkv", tmp_path, 1024, runner=short_runner)


def test_intake_rejects_unreadable_media(tmp_path: Path) -> None:
    def bad_runner(*args, **_kwargs) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, args[0], stderr="invalid data")

    with pytest.raises(MediaIntakeError, match="not a readable video"):
        intake_video(io.BytesIO(b"fixture"), "sample.mp4", tmp_path, 1024, runner=bad_runner)

    assert not (tmp_path / "source.mp4").exists()
