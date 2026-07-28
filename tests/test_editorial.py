from __future__ import annotations

import pytest
from pydantic import ValidationError

from resono_clipper.editorial import EditorialError, EditorialLedgerService, context_windows
from resono_clipper.models import (
    CandidateDecision,
    ClipCandidate,
    EditorialLedger,
    EditorialNote,
    EditorialNoteCreate,
    EditorialNoteUpdate,
    EditorialNoteIntent,
    EditorialRevisionPlan,
    ResearchCitation,
    ResearchRecord,
    RevisionArtifacts,
    ScoreDimensions,
)
from resono_clipper.projects import ProjectStore, write_json_atomic

from .conftest import project_state


def _candidate(*, preview_path: str | None = "previews/clip-01.mp4") -> ClipCandidate:
    return ClipCandidate(
        id="clip-01",
        coarse_start=10,
        coarse_end=50,
        start=10,
        end=50,
        title="A complete demonstration",
        reason="It contains one complete, useful visual idea.",
        scores=ScoreDimensions(
            hook=4,
            self_contained=5,
            value=4,
            ending=4,
            energy=3,
            visual_interest=4,
            request_fit=4,
            overall=4.0,
        ),
        decision=CandidateDecision.PENDING,
        preview_path=preview_path,
    )


def _saved_project(settings, *, preview_path: str | None = "previews/clip-01.mp4"):
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.candidates = [_candidate(preview_path=preview_path)]
    store.save(project)
    return store, project


def test_initialize_candidate_creates_idempotent_local_ledger(settings) -> None:
    store, original = _saved_project(settings)
    service = EditorialLedgerService(store)

    initialized, ledger = service.initialize_candidate(original.id, "clip-01")

    assert initialized.editorial is not None
    assert initialized.editorial.selected_candidate_ids == ["clip-01"]
    assert initialized.editorial.status.value == "reviewing"
    assert initialized.candidates == original.candidates
    assert service.load_brief(original.id).grounded_research_enabled is False
    assert len(ledger.histories) == 1
    version = ledger.histories[0].versions[0]
    assert version.id == "clip-01-v1"
    assert version.parent_id is None
    assert version.source_start == 10
    assert version.source_end == 50
    assert version.artifacts.preview_path == "previews/clip-01.mp4"
    assert service.ledger_path(original.id).is_file()
    assert not list(service.editorial_dir(original.id).glob(".*.tmp"))

    repeated_project, repeated_ledger = service.initialize_candidate(original.id, "clip-01")
    assert repeated_project.editorial is not None
    assert repeated_project.editorial.selected_candidate_ids == ["clip-01"]
    assert len(repeated_ledger.histories) == 1
    assert len(repeated_ledger.histories[0].versions) == 1

    restarted_service = EditorialLedgerService(ProjectStore(settings))
    restarted_ledger = restarted_service.load_ledger(original.id)
    assert restarted_ledger.model_dump(mode="json") == repeated_ledger.model_dump(mode="json")


def test_initialize_candidate_requires_existing_preview(settings) -> None:
    store, project = _saved_project(settings, preview_path=None)

    with pytest.raises(EditorialError, match="completed local preview"):
        EditorialLedgerService(store).initialize_candidate(project.id, "clip-01")


def test_candidate_time_mapping_and_context_selection_are_bounded(settings) -> None:
    store, project = _saved_project(settings)
    service = EditorialLedgerService(store)
    _initialized, ledger = service.initialize_candidate(project.id, "clip-01")
    version = ledger.histories[0].versions[0]

    assert service.map_candidate_time(version, 15, 61) == 25
    with pytest.raises(EditorialError, match="outside the current revision"):
        service.map_candidate_time(version, 41, 61)

    interior_note = EditorialNote(
        id="note-abcdef123456",
        candidate_id="clip-01",
        version_id="clip-01-v1",
        intent=EditorialNoteIntent.CLARIFY_HOOK,
        source_time=25,
        candidate_time=15,
        ready=True,
    )
    candidate_context = service.select_context(version, [interior_note], 61)
    assert candidate_context.kind == "candidate"
    assert (candidate_context.source_start, candidate_context.source_end) == (10, 50)

    with pytest.raises(EditorialError, match="Only ready"):
        service.select_context(version, [interior_note.model_copy(update={"ready": False})], 61)

    earlier_note = interior_note.model_copy(
        update={
            "id": "note-fedcba654321",
            "intent": EditorialNoteIntent.START_EARLIER,
            "source_time": 6,
            "candidate_time": None,
        }
    )
    source_context = service.select_context(version, [earlier_note], 61)
    assert source_context.kind == "source_context"
    assert (source_context.source_start, source_context.source_end) == (1, 55)

    too_wide_note = earlier_note.model_copy(update={"source_time": 200})
    complete_context = service.select_context(version, [too_wide_note], 300)
    windows = context_windows(complete_context)
    assert (complete_context.source_start, complete_context.source_end) == (5, 205)
    assert [(window.source_start, window.source_end) for window in windows] == [(5, 125), (120, 205)]
    assert all(window.duration_seconds <= 120 for window in windows)


def test_local_notes_persist_update_and_delete_without_media_work(settings) -> None:
    store, project = _saved_project(settings)
    service = EditorialLedgerService(store)

    note = service.create_note(
        project.id,
        "clip-01",
        EditorialNoteCreate(
            intent=EditorialNoteIntent.START_EARLIER,
            source_time=8,
            candidate_time=None,
            text="Show the prior screen for context.",
            ready=False,
        ),
        id_factory=lambda _length: "abc123def456",
    )

    assert note.id == "note-abc123def456"
    history = service.load_history(project.id, "clip-01")
    assert history is not None
    assert history.versions[0].id == "clip-01-v1"
    assert history.notes == [note]

    updated = service.update_note(
        project.id,
        note.id,
        EditorialNoteUpdate(text="Show the prior screen for context before the hook.", ready=True),
    )
    assert updated.ready is True
    assert updated.text.endswith("before the hook.")
    assert updated.created_at == note.created_at
    assert updated.updated_at >= note.updated_at

    service.delete_note(project.id, note.id)
    remaining = service.load_history(project.id, "clip-01")
    assert remaining is not None
    assert remaining.notes == []
    assert remaining.versions[0].id == "clip-01-v1"
    assert not list(service.editorial_dir(project.id).glob(".*.tmp"))


def test_local_notes_reject_mismatched_or_out_of_range_times(settings) -> None:
    store, project = _saved_project(settings)
    service = EditorialLedgerService(store)

    with pytest.raises(EditorialError, match="do not refer to the same moment"):
        service.create_note(
            project.id,
            "clip-01",
            EditorialNoteCreate(
                intent=EditorialNoteIntent.END_EARLIER,
                source_time=24,
                candidate_time=15,
            ),
        )

    with pytest.raises(EditorialError, match="outside the current revision"):
        service.create_note(
            project.id,
            "clip-01",
            EditorialNoteCreate(
                intent=EditorialNoteIntent.END_EARLIER,
                source_time=55,
                candidate_time=45,
            ),
        )


def test_editorial_models_reject_unsafe_or_incomplete_data() -> None:
    with pytest.raises(ValidationError, match="requires a short explanation"):
        EditorialNote(
            id="note-abcdef123456",
            candidate_id="clip-01",
            version_id="clip-01-v1",
            intent=EditorialNoteIntent.OTHER,
            source_time=12,
        )

    with pytest.raises(ValidationError, match="requires an insufficient_reason"):
        EditorialRevisionPlan(
            action="needs_user_clarification",
            decision_summary="The source context is too broad.",
            caption_policy="none",
            audio_policy="no_audio",
        )

    with pytest.raises(ValidationError, match=r"absolute HTTP\(S\) URL"):
        ResearchCitation(title="Unsafe", url="file:///tmp/local")


def test_optional_research_record_is_local_and_atomic(settings) -> None:
    store, project = _saved_project(settings)
    service = EditorialLedgerService(store)

    assert service.load_research(project.id) is None
    service.save_research(
        project.id,
        ResearchRecord(
            citations=[ResearchCitation(title="Official source", url="https://example.com/source")],
            search_queries=["social video hook examples"],
        ),
    )

    loaded = service.load_research(project.id)
    assert loaded is not None
    assert loaded.citations[0].url == "https://example.com/source"
    assert not list(service.editorial_dir(project.id).glob(".*.tmp"))


def test_ledger_rejects_wrong_source_and_unsafe_artifact_path(settings) -> None:
    store, project = _saved_project(settings)
    service = EditorialLedgerService(store)
    write_json_atomic(
        service.ledger_path(project.id),
        EditorialLedger(source_sha256="b" * 64).model_dump(mode="json"),
    )

    with pytest.raises(EditorialError, match="different source video"):
        service.load_ledger(project.id)

    with pytest.raises(ValidationError, match="safe relative path"):
        RevisionArtifacts(preview_path="../../outside.mp4")
