"""Local-only Phase 7 editorial ledger foundation.

This module intentionally has no HTTP routes, Gemini client, media upload, or
FFmpeg call. It owns only validated JSON records that later phases will use.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import secrets

from .models import (
    CandidateRevisionHistory,
    CandidateCreativeDirection,
    ClipCandidate,
    CreativeDirectionDocument,
    CreativeDirectionInput,
    EditorialBrief,
    EditorialIndex,
    EditorialNote,
    EditorialNoteCreate,
    EditorialNoteIntent,
    EditorialNoteUpdate,
    EditorialProjectStatus,
    EditorialLedger,
    ProjectState,
    ProjectCreativeDirection,
    ResearchRecord,
    RevisionArtifacts,
    RevisionVersion,
    utc_now,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore, write_json_atomic


CONTEXT_MARGIN_SECONDS = 5.0
MAX_CONTEXT_WINDOW_SECONDS = 120.0
CONTEXT_WINDOW_OVERLAP_SECONDS = 5.0


class EditorialError(ValueError):
    """Raised when the local editorial ledger cannot be used safely."""


@dataclass(frozen=True)
class ContextSelection:
    """The complete source interval required by one editorial resolution."""

    kind: str
    source_start: float
    source_end: float

    @property
    def duration_seconds(self) -> float:
        return self.source_end - self.source_start


@dataclass(frozen=True)
class ContextWindow:
    """One stable bounded provider window inside a complete context selection."""

    id: str
    index: int
    count: int
    kind: str
    source_start: float
    source_end: float

    @property
    def duration_seconds(self) -> float:
        return self.source_end - self.source_start

    def as_selection(self) -> ContextSelection:
        return ContextSelection(kind=self.kind, source_start=self.source_start, source_end=self.source_end)


def context_windows(
    context: ContextSelection,
    *,
    max_seconds: float = MAX_CONTEXT_WINDOW_SECONDS,
    overlap_seconds: float = CONTEXT_WINDOW_OVERLAP_SECONDS,
) -> tuple[ContextWindow, ...]:
    """Page a complete interval without making its total duration an error."""

    if (
        context.source_start < 0
        or context.source_start >= context.source_end
        or max_seconds <= 0
        or overlap_seconds < 0
        or overlap_seconds >= max_seconds
    ):
        raise EditorialError("The editorial context window settings are invalid.")
    ranges: list[tuple[float, float]] = []
    start = context.source_start
    while start < context.source_end:
        end = min(context.source_end, start + max_seconds)
        ranges.append((round(start, 6), round(end, 6)))
        if end >= context.source_end:
            break
        start = end - overlap_seconds
    count = len(ranges)
    windows = tuple(
        ContextWindow(
            id=f"context-window-{index:04d}-of-{count:04d}",
            index=index,
            count=count,
            kind=context.kind,
            source_start=start,
            source_end=end,
        )
        for index, (start, end) in enumerate(ranges, start=1)
    )
    validate_context_windows(context, windows, max_seconds=max_seconds, overlap_seconds=overlap_seconds)
    return windows


def validate_context_windows(
    context: ContextSelection,
    windows: tuple[ContextWindow, ...] | list[ContextWindow],
    *,
    max_seconds: float = MAX_CONTEXT_WINDOW_SECONDS,
    overlap_seconds: float = CONTEXT_WINDOW_OVERLAP_SECONDS,
) -> None:
    """Reject missing, duplicate, reordered, oversized, or altered windows."""

    ranges: list[tuple[float, float]] = []
    start = context.source_start
    while start < context.source_end:
        end = min(context.source_end, start + max_seconds)
        ranges.append((round(start, 6), round(end, 6)))
        if end >= context.source_end:
            break
        start = end - overlap_seconds
    if len(windows) != len(ranges):
        raise EditorialError("The editorial context windows are incomplete.")
    for index, (window, (start, end)) in enumerate(zip(windows, ranges, strict=True), start=1):
        if (
            window.id != f"context-window-{index:04d}-of-{len(ranges):04d}"
            or window.index != index
            or window.count != len(ranges)
            or window.kind != context.kind
            or abs(window.source_start - start) > 0.01
            or abs(window.source_end - end) > 0.01
            or window.duration_seconds > max_seconds + 0.01
        ):
            raise EditorialError("The editorial context windows do not match the complete selected context.")


class EditorialLedgerService:
    """Read and write the durable local editorial files for existing projects."""

    def __init__(self, store: ProjectStore) -> None:
        self._store = store

    def editorial_dir(self, project_id: str) -> Path:
        return self._store.project_dir(project_id) / "editorial"

    def brief_path(self, project_id: str) -> Path:
        return self.editorial_dir(project_id) / "brief.json"

    def ledger_path(self, project_id: str) -> Path:
        return self.editorial_dir(project_id) / "revisions.json"

    def research_path(self, project_id: str) -> Path:
        return self.editorial_dir(project_id) / "research.json"

    def creative_directions_path(self, project_id: str) -> Path:
        return self.editorial_dir(project_id) / "creative-directions.json"

    def load_brief(self, project_id: str) -> EditorialBrief:
        return self._load_model(self.brief_path(project_id), EditorialBrief, "editorial brief")

    def save_brief(self, project_id: str, brief: EditorialBrief) -> None:
        self._save_model(self.brief_path(project_id), brief)

    def load_ledger(self, project_id: str) -> EditorialLedger:
        project = self._store.load(project_id)
        ledger = self._load_model(self.ledger_path(project_id), EditorialLedger, "editorial ledger")
        if ledger.source_sha256 != project.source.sha256:
            raise EditorialError("The editorial ledger belongs to a different source video.")
        return ledger

    def save_ledger(self, project_id: str, ledger: EditorialLedger) -> None:
        project = self._store.load(project_id)
        if ledger.source_sha256 != project.source.sha256:
            raise EditorialError("The editorial ledger source hash does not match this project.")
        self._save_model(self.ledger_path(project_id), ledger)

    def load_research(self, project_id: str) -> ResearchRecord | None:
        path = self.research_path(project_id)
        if not path.exists():
            return None
        return self._load_model(path, ResearchRecord, "editorial research record")

    def save_research(self, project_id: str, record: ResearchRecord) -> None:
        self._save_model(self.research_path(project_id), record)

    def load_creative_direction(self, project_id: str, candidate_id: str) -> CandidateCreativeDirection:
        """Read local direction for one selected clip without creating a new record."""

        project = self._store.load(project_id)
        _find_candidate(project, candidate_id)
        _require_editorial_selection(project, candidate_id)
        path = self.creative_directions_path(project_id)
        if not path.exists():
            return CandidateCreativeDirection(candidate_id=candidate_id)
        document = self._load_model(path, CreativeDirectionDocument, "creative directions")
        override = next(
            (direction for direction in document.directions if direction.candidate_id == candidate_id),
            None,
        )
        if override is not None:
            return override
        return CandidateCreativeDirection(candidate_id=candidate_id, **document.shared.model_dump())

    def load_shared_creative_direction(self, project_id: str) -> ProjectCreativeDirection:
        self._store.load(project_id)
        path = self.creative_directions_path(project_id)
        if not path.exists():
            return ProjectCreativeDirection()
        return self._load_model(path, CreativeDirectionDocument, "creative directions").shared

    def save_shared_creative_direction(
        self,
        project_id: str,
        direction_input: CreativeDirectionInput,
    ) -> ProjectCreativeDirection:
        self._store.load(project_id)
        path = self.creative_directions_path(project_id)
        document = (
            self._load_model(path, CreativeDirectionDocument, "creative directions")
            if path.exists()
            else CreativeDirectionDocument()
        )
        document.shared = ProjectCreativeDirection(updated_at=utc_now(), **direction_input.model_dump())
        self._save_model(path, document)
        return document.shared

    def save_creative_direction(
        self,
        project_id: str,
        candidate_id: str,
        direction_input: CreativeDirectionInput,
    ) -> CandidateCreativeDirection:
        """Persist direction only; this deliberately cannot invoke AI or media work."""

        project = self._store.load(project_id)
        _find_candidate(project, candidate_id)
        _require_editorial_selection(project, candidate_id)
        path = self.creative_directions_path(project_id)
        document = (
            self._load_model(path, CreativeDirectionDocument, "creative directions")
            if path.exists()
            else CreativeDirectionDocument()
        )
        direction = CandidateCreativeDirection(
            candidate_id=candidate_id,
            updated_at=utc_now(),
            **direction_input.model_dump(),
        )
        document.directions = [item for item in document.directions if item.candidate_id != candidate_id]
        document.directions.append(direction)
        self._save_model(path, document)
        return direction

    def creative_direction_context(self, project_id: str, candidate_id: str) -> dict[str, object]:
        project = self._store.load(project_id)
        _find_candidate(project, candidate_id)
        _require_editorial_selection(project, candidate_id)
        path = self.creative_directions_path(project_id)
        if not path.exists():
            return {"direction": CandidateCreativeDirection(candidate_id=candidate_id), "is_override": False}
        document = self._load_model(path, CreativeDirectionDocument, "creative directions")
        override = next(
            (direction for direction in document.directions if direction.candidate_id == candidate_id),
            None,
        )
        if override is not None:
            return {"direction": override, "is_override": True}
        return {
            "direction": CandidateCreativeDirection(candidate_id=candidate_id, **document.shared.model_dump()),
            "is_override": False,
        }

    def delete_creative_direction_override(self, project_id: str, candidate_id: str) -> None:
        project = self._store.load(project_id)
        _find_candidate(project, candidate_id)
        _require_editorial_selection(project, candidate_id)
        path = self.creative_directions_path(project_id)
        if not path.exists():
            return
        document = self._load_model(path, CreativeDirectionDocument, "creative directions")
        document.directions = [item for item in document.directions if item.candidate_id != candidate_id]
        self._save_model(path, document)

    def initialize_candidate(self, project_id: str, candidate_id: str) -> tuple[ProjectState, EditorialLedger]:
        """Seed one immutable v1 history from a real Phase One candidate.

        This is idempotent: re-running it repairs a missing project index but
        never adds another initial version or changes the original candidate.
        """

        project = self._store.load(project_id)
        candidate = _find_candidate(project, candidate_id)
        if candidate.preview_path is None:
            raise EditorialError("A candidate needs a completed local preview before editorial review can begin.")

        ledger_path = self.ledger_path(project_id)
        if ledger_path.exists():
            ledger = self.load_ledger(project_id)
        else:
            ledger = EditorialLedger(source_sha256=project.source.sha256)

        if not any(history.candidate_id == candidate.id for history in ledger.histories):
            ledger.histories.append(_initial_history(project, candidate))
            self.save_ledger(project_id, ledger)

        brief_path = self.brief_path(project_id)
        if not brief_path.exists():
            self.save_brief(
                project_id,
                EditorialBrief(strategy_summary=project.request.strategy_summary),
            )

        index = project.editorial.model_copy(deep=True) if project.editorial is not None else EditorialIndex()
        if candidate.id not in index.selected_candidate_ids:
            index.selected_candidate_ids.append(candidate.id)
        index.status = EditorialProjectStatus.REVIEWING
        project.editorial = index
        self._store.save(project)
        return project, ledger

    def load_history(self, project_id: str, candidate_id: str) -> CandidateRevisionHistory | None:
        """Return one selected candidate's durable history without creating it."""

        project = self._store.load(project_id)
        _find_candidate(project, candidate_id)
        if not self.ledger_path(project_id).exists():
            return None
        ledger = self.load_ledger(project_id)
        return _find_history(ledger, candidate_id)

    def create_note(
        self,
        project_id: str,
        candidate_id: str,
        note_input: EditorialNoteCreate,
        id_factory=secrets.token_hex,
    ) -> EditorialNote:
        """Persist one user note only; this never invokes AI or media work."""

        project, ledger = self.initialize_candidate(project_id, candidate_id)
        history = _require_history(ledger, candidate_id)
        version = history.versions[-1]
        _validate_note_timing(project, version, note_input.source_time, note_input.candidate_time)
        note = EditorialNote(
            id=f"note-{id_factory(6)}",
            candidate_id=candidate_id,
            version_id=version.id,
            intent=note_input.intent,
            source_time=note_input.source_time,
            candidate_time=note_input.candidate_time,
            text=note_input.text.strip(),
            ready=note_input.ready,
        )
        if any(existing.id == note.id for existing in history.notes):
            raise EditorialError("Could not allocate a unique local editorial note ID.")
        history.notes.append(note)
        self.save_ledger(project.id, ledger)
        return note

    def update_note(self, project_id: str, note_id: str, update: EditorialNoteUpdate) -> EditorialNote:
        """Edit an unresolved local note while preserving append-only versions."""

        project = self._store.load(project_id)
        ledger = self.load_ledger(project_id)
        history, note = _find_note(ledger, note_id)
        if _note_is_referenced(history, note_id):
            raise EditorialError("A note used by a completed revision cannot be edited.")

        payload = note.model_dump()
        payload.update(update.model_dump(exclude_unset=True))
        payload["text"] = payload["text"].strip()
        payload["updated_at"] = utc_now()
        revised_note = EditorialNote.model_validate(payload)
        version = _find_version(history, revised_note.version_id)
        _validate_note_timing(project, version, revised_note.source_time, revised_note.candidate_time)

        note_index = history.notes.index(note)
        history.notes[note_index] = revised_note
        self.save_ledger(project_id, ledger)
        return revised_note

    def delete_note(self, project_id: str, note_id: str) -> None:
        """Delete an unresolved note; historical revision references are immutable."""

        ledger = self.load_ledger(project_id)
        history, _note = _find_note(ledger, note_id)
        if _note_is_referenced(history, note_id):
            raise EditorialError("A note used by a completed revision cannot be deleted.")
        history.notes = [note for note in history.notes if note.id != note_id]
        self.save_ledger(project_id, ledger)

    def map_candidate_time(
        self,
        version: RevisionVersion,
        candidate_time: float,
        source_duration: float,
    ) -> float:
        """Translate a candidate-player offset to a verified source timestamp."""

        if candidate_time < 0:
            raise EditorialError("Candidate time cannot be negative.")
        source_time = version.source_start + candidate_time
        if source_time > version.source_end or source_time > source_duration:
            raise EditorialError("Candidate time falls outside the current revision.")
        return source_time

    def select_context(
        self,
        version: RevisionVersion,
        notes: list[EditorialNote],
        source_duration: float,
    ) -> ContextSelection:
        """Choose the complete future analysis interval without generating media."""

        if source_duration <= 0:
            raise EditorialError("Source duration must be positive.")
        if not notes:
            raise EditorialError("At least one ready editorial note is required.")
        for note in notes:
            if not note.ready:
                raise EditorialError("Only ready editorial notes can be resolved.")
            if note.version_id != version.id:
                raise EditorialError("All editorial notes must belong to the current revision.")
            if note.source_time > source_duration:
                raise EditorialError("An editorial note falls outside the source video.")

        needs_original_context = any(
            note.intent in {EditorialNoteIntent.START_EARLIER, EditorialNoteIntent.END_LATER}
            or note.source_time < version.source_start
            or note.source_time > version.source_end
            for note in notes
        )
        if not needs_original_context:
            return ContextSelection(
                kind="candidate",
                source_start=version.source_start,
                source_end=version.source_end,
            )

        source_start = max(0.0, min([version.source_start, *(note.source_time for note in notes)]) - CONTEXT_MARGIN_SECONDS)
        source_end = min(source_duration, max([version.source_end, *(note.source_time for note in notes)]) + CONTEXT_MARGIN_SECONDS)
        return ContextSelection(kind="source_context", source_start=source_start, source_end=source_end)

    @staticmethod
    def _load_model(path: Path, model_type, description: str):  # type: ignore[no-untyped-def]
        if not path.is_file():
            raise EditorialError(f"The {description} has not been initialized for this project.")
        try:
            return model_type.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise EditorialError(f"The {description} could not be read safely.") from error

    @staticmethod
    def _save_model(path: Path, model) -> None:  # type: ignore[no-untyped-def]
        try:
            write_json_atomic(path, model.model_dump(mode="json"))
        except ProjectStateError as error:
            raise EditorialError("The local editorial record could not be saved safely.") from error


def _find_candidate(project: ProjectState, candidate_id: str) -> ClipCandidate:
    for candidate in project.candidates:
        if candidate.id == candidate_id:
            return candidate
    raise EditorialError("The requested candidate was not found in this project.")


def _require_editorial_selection(project: ProjectState, candidate_id: str) -> None:
    if project.editorial is None or candidate_id not in project.editorial.selected_candidate_ids:
        raise EditorialError("Keep this clip and continue to the creative workspace before saving direction.")


def _initial_history(project: ProjectState, candidate: ClipCandidate) -> CandidateRevisionHistory:
    if candidate.preview_path is None:
        raise EditorialError("A candidate needs a completed local preview before editorial review can begin.")
    return CandidateRevisionHistory(
        candidate_id=candidate.id,
        versions=[
            RevisionVersion(
                id=f"{candidate.id}-v1",
                parent_id=None,
                source_sha256=project.source.sha256,
                source_start=candidate.start,
                source_end=candidate.end,
                decision_summary="Initial Gemini-selected candidate.",
                artifacts=RevisionArtifacts(preview_path=candidate.preview_path),
            )
        ],
    )


def _find_history(ledger: EditorialLedger, candidate_id: str) -> CandidateRevisionHistory | None:
    return next((history for history in ledger.histories if history.candidate_id == candidate_id), None)


def _require_history(ledger: EditorialLedger, candidate_id: str) -> CandidateRevisionHistory:
    history = _find_history(ledger, candidate_id)
    if history is None:
        raise EditorialError("The candidate has not been initialized for editorial review.")
    return history


def _find_version(history: CandidateRevisionHistory, version_id: str) -> RevisionVersion:
    version = next((version for version in history.versions if version.id == version_id), None)
    if version is None:
        raise EditorialError("The editorial note references an unknown revision.")
    return version


def _find_note(ledger: EditorialLedger, note_id: str) -> tuple[CandidateRevisionHistory, EditorialNote]:
    for history in ledger.histories:
        for note in history.notes:
            if note.id == note_id:
                return history, note
    raise EditorialError("The requested editorial note was not found.")


def _note_is_referenced(history: CandidateRevisionHistory, note_id: str) -> bool:
    return any(note_id in version.note_ids for version in history.versions)


def _validate_note_timing(
    project: ProjectState,
    version: RevisionVersion,
    source_time: float,
    candidate_time: float | None,
) -> None:
    if source_time > project.source.duration_seconds:
        raise EditorialError("An editorial note falls outside the source video.")
    if candidate_time is None:
        return
    expected_source_time = version.source_start + candidate_time
    if expected_source_time > version.source_end or expected_source_time > project.source.duration_seconds:
        raise EditorialError("Candidate time falls outside the current revision.")
    if abs(expected_source_time - source_time) > 0.01:
        raise EditorialError("Candidate and source timestamps do not refer to the same moment.")
