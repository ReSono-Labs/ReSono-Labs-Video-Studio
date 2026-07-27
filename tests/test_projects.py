from __future__ import annotations

import pytest

from resono_clipper.models import ProjectStatus, Stage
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
