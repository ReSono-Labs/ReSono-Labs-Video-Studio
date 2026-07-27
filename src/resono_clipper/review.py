"""Small persisted review edits: decision changes and word-snapped boundaries."""

from __future__ import annotations

import re
from pathlib import Path

from .models import CandidateUpdate, ClipCandidate, ProjectState, ProjectStatus, Stage, TranscriptWord
from .projects import ProjectStore
from .transcribe import load_transcript


MIN_CLIP_SECONDS = 20.0
MAX_CLIP_SECONDS = 60.0


class ReviewError(RuntimeError):
    """A safe validation message for the local review page."""


class CandidateReviewService:
    def __init__(self, store: ProjectStore) -> None:
        self._store = store

    def update(self, project_id: str, candidate_id: str, update: CandidateUpdate) -> tuple[ProjectState, bool]:
        project = self._store.load(project_id)
        project_dir = self._store.project_dir(project.id)
        index = next((i for i, candidate in enumerate(project.candidates) if candidate.id == candidate_id), None)
        if index is None:
            raise ReviewError("Clip candidate was not found.")
        candidate = project.candidates[index]
        boundary_changed = update.start is not None or update.end is not None
        if boundary_changed:
            if project.editorial is not None and candidate_id in project.editorial.selected_candidate_ids:
                raise ReviewError(
                    "This candidate has local editorial history. Use its timestamped editorial notes for boundary changes."
                )
            words = [word for segment in load_transcript(project_dir).segments for word in segment.words]
            requested_start = update.start if update.start is not None else candidate.start
            requested_end = update.end if update.end is not None else candidate.end
            start = _nearest_start(words, requested_start) if words else round(requested_start, 2)
            end = _nearest_end(words, requested_end) if words else round(requested_end, 2)
            if not 0 <= start < end <= project.source.duration_seconds:
                raise ReviewError("Clip boundaries must remain inside the source video.")
            if not MIN_CLIP_SECONDS <= end - start <= MAX_CLIP_SECONDS:
                raise ReviewError("Clip length must stay between 20 and 60 seconds.")
            transcript = _transcript_for(words, start, end) if words else ""
            if words and not transcript:
                raise ReviewError("The adjusted clip must contain local transcript words.")
            candidate = candidate.model_copy(
                update={
                    "start": start,
                    "end": end,
                    "transcript": transcript,
                    "framing_mode": None,
                    "preview_path": None,
                    "output_path": None,
                }
            )
            _remove_preview_artifacts(project_dir, candidate.id)
            for stage in (Stage.REFRAMING, Stage.PREVIEW):
                if stage in project.completed_stages:
                    project.completed_stages.remove(stage)
        if update.decision is not None:
            candidate = candidate.model_copy(update={"decision": update.decision})
        project.candidates[index] = candidate
        project.status = ProjectStatus.REVIEW
        project.active_stage = None
        project.error = None
        self._store.save(project)
        return project, boundary_changed


def _nearest_start(words: list[TranscriptWord], value: float) -> float:
    return min((word.start for word in words), key=lambda boundary: abs(boundary - value))


def _nearest_end(words: list[TranscriptWord], value: float) -> float:
    return min((word.end for word in words), key=lambda boundary: abs(boundary - value))


def _transcript_for(words: list[TranscriptWord], start: float, end: float) -> str:
    return re.sub(r"\s+", " ", "".join(word.text for word in words if word.end > start and word.start < end)).strip()


def _remove_preview_artifacts(project_dir: Path, candidate_id: str) -> None:
    for path in (project_dir / "previews" / f"{candidate_id}.mp4", project_dir / "subtitles" / f"{candidate_id}.ass"):
        path.unlink(missing_ok=True)
