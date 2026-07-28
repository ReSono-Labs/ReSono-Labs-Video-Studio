from __future__ import annotations

import pytest

from resono_clipper.models import ActiveOperation, OperationKind, ProjectStatus, Stage
from resono_clipper.projects import ProjectNotFoundError, ProjectStore

from .conftest import project_state


def test_store_saves_and_loads_state_atomically(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)

    store.save(project)

    assert store.load(project_id).model_dump(mode="json") == project.model_dump(mode="json")
    assert not list(project_dir.glob(".project.json.*.tmp"))


def test_store_rejects_unsafe_project_path(settings) -> None:
    store = ProjectStore(settings)

    with pytest.raises(ProjectNotFoundError):
        store.project_dir("../../etc/passwd")


def test_startup_recovers_interrupted_project(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.status = ProjectStatus.ANALYZING
    project.active_stage = Stage.TRANSCRIPTION
    store.save(project)

    assert store.recover_interrupted_projects() == [project_id]
    recovered = store.load(project_id)
    assert recovered.status == ProjectStatus.FAILED
    assert recovered.active_stage == Stage.TRANSCRIPTION
    assert recovered.error is not None


def test_cancel_request_is_durable_and_legacy_operation_defaults_remain_readable(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.status = ProjectStatus.RENDERING
    project.active_stage = Stage.PREVIEW
    project.active_operation = ActiveOperation(
        id="a" * 12,
        kind=OperationKind.ANALYSIS,
        stage=Stage.PREVIEW,
        milestone="Rendering one bounded preview unit",
        completed_units=2,
        total_units=6,
        current_unit="clip-01 render",
    )
    store.save(project)

    cancelled = store.request_operation_cancel(project_id)

    assert cancelled.active_operation is not None
    assert cancelled.active_operation.cancel_requested is True
    assert "Cancellation requested" in cancelled.active_operation.milestone
    reloaded = store.load(project_id)
    assert reloaded.active_operation is not None
    assert reloaded.active_operation.current_unit == "clip-01 render"
    assert reloaded.active_operation.cancel_requested is True
    legacy_payload = reloaded.active_operation.model_dump(mode="json")
    legacy_payload.pop("current_unit")
    legacy_payload.pop("cancel_requested")
    legacy = ActiveOperation.model_validate(legacy_payload)
    assert legacy.current_unit is None
    assert legacy.cancel_requested is False


def test_store_lists_only_valid_projects_newest_first(settings) -> None:
    store = ProjectStore(settings)
    first_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    second_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123457")
    first = project_state(first_id)
    second = project_state(second_id)
    store.save(first)
    store.save(second)
    (settings.work_dir / "not-a-project").mkdir()

    listed = store.list_projects()

    assert [project.id for project in listed] == [second_id, first_id]
