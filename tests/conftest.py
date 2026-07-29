from __future__ import annotations

from pathlib import Path

import pytest

from resono_clipper.config import Settings
from resono_clipper.models import InterviewDocument, ProjectState, SourceInfo


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        project_dir=tmp_path,
        work_dir=tmp_path / "work",
        output_dir=tmp_path / "outputs",
        host="127.0.0.1",
        port=8765,
        whisper_model="small.en",
        gemini_model="gemini-3.6-flash",
        gemini_director_model="gemini-3.6-flash",
        gemini_tts_model="gemini-3.1-flash-tts-preview",
        max_upload_bytes=1024 * 1024,
    )


def source_info() -> SourceInfo:
    return SourceInfo(
        original_name="fixture.mp4",
        working_path="source.mp4",
        sha256="a" * 64,
        duration_seconds=61.0,
        width=1280,
        height=720,
        fps=30.0,
        has_audio=True,
    )


def project_state(project_id: str = "abcdef123456") -> ProjectState:
    return ProjectState(id=project_id, source=source_info())


class ReadyInterviewService:
    """Minimal ready planning seam for tests that exercise later analysis stages."""

    def load(self, _project_id: str) -> InterviewDocument:
        return InterviewDocument(ready=True)
