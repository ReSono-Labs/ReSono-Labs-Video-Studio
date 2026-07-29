"""Safe local project-state storage."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import Callable

from .config import Settings
from .models import ProjectState, ProjectStatus, utc_now


PROJECT_ID_PATTERN = re.compile(r"[a-z0-9]{12}\Z")


class ProjectNotFoundError(FileNotFoundError):
    """Raised when a requested local project does not exist."""


class ProjectStateError(ValueError):
    """Raised when persisted project state is unreadable or invalid."""


class ProjectStore:
    """Read and atomically write validated project JSON under the work directory."""

    def __init__(self, settings: Settings, clock: Callable[[], datetime] = utc_now) -> None:
        self._settings = settings
        self._clock = clock
        self._lock = RLock()

    @property
    def work_dir(self) -> Path:
        return self._settings.work_dir

    def project_dir(self, project_id: str) -> Path:
        if not PROJECT_ID_PATTERN.fullmatch(project_id):
            raise ProjectNotFoundError("Project was not found.")
        candidate = (self.work_dir / project_id).resolve()
        try:
            candidate.relative_to(self.work_dir.resolve())
        except ValueError as error:
            raise ProjectNotFoundError("Project was not found.") from error
        return candidate

    def state_path(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "project.json"

    def create_project_directory(self, id_factory: Callable[[], str] | None = None) -> tuple[str, Path]:
        """Reserve an empty, internally named directory for one project."""

        create_id = id_factory or _new_project_id
        self.work_dir.mkdir(parents=True, exist_ok=True)
        for _ in range(10):
            project_id = create_id()
            if not PROJECT_ID_PATTERN.fullmatch(project_id):
                raise ProjectStateError("Project ID factory returned an invalid ID.")
            directory = self.project_dir(project_id)
            try:
                directory.mkdir()
            except FileExistsError:
                continue

            for name in ("frames", "previews", "subtitles", "logs"):
                (directory / name).mkdir()
            return project_id, directory
        raise ProjectStateError("Could not reserve a unique local project directory.")

    def load(self, project_id: str) -> ProjectState:
        with self._lock:
            path = self.state_path(project_id)
            if not path.is_file():
                raise ProjectNotFoundError("Project was not found.")
            try:
                return ProjectState.model_validate_json(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as error:
                raise ProjectStateError("Project state could not be read safely.") from error

    def save(self, project: ProjectState) -> None:
        with self._lock:
            current: ProjectState | None = None
            if self.state_path(project.id).is_file():
                current = self.load(project.id)
            if (
                current is not None
                and current.active_operation is not None
                and project.active_operation is not None
                and current.active_operation.id == project.active_operation.id
                and current.active_operation.heartbeat_at > project.active_operation.heartbeat_at
            ):
                project.active_operation.heartbeat_at = current.active_operation.heartbeat_at
            if (
                current is not None
                and current.active_operation is not None
                and project.active_operation is not None
                and current.active_operation.id == project.active_operation.id
                and current.active_operation.cancel_requested
            ):
                project.active_operation.cancel_requested = True
            project.state_revision = max(
                project.state_revision,
                current.state_revision if current is not None else 0,
            ) + 1
            project.updated_at = self._clock()
            write_json_atomic(self.state_path(project.id), project.model_dump(mode="json"))

    def heartbeat(self, project_id: str, operation_id: str) -> bool:
        """Refresh only the matching durable operation without changing its milestone."""

        with self._lock:
            project = self.load(project_id)
            if project.active_operation is None or project.active_operation.id != operation_id:
                return False
            project.active_operation.heartbeat_at = self._clock()
            self.save(project)
            return True

    def request_operation_cancel(self, project_id: str) -> ProjectState:
        """Persist a cooperative stop request for the one active local operation."""

        with self._lock:
            project = self.load(project_id)
            if project.active_operation is None:
                raise ProjectStateError("There is no active local operation to cancel.")
            if project.active_operation.retryable:
                raise ProjectStateError(
                    "The local operation is not running. Use retry to continue from saved work."
                )
            project.active_operation.cancel_requested = True
            project.active_operation.milestone = (
                "Cancellation requested — finishing the current bounded work unit."
            )
            project.active_operation.heartbeat_at = self._clock()
            self.save(project)
            return project

    def list_projects(self) -> list[ProjectState]:
        """Return valid local projects newest first for the small resume picker."""

        if not self.work_dir.is_dir():
            return []
        projects: list[ProjectState] = []
        for candidate_dir in self.work_dir.iterdir():
            if not candidate_dir.is_dir() or not PROJECT_ID_PATTERN.fullmatch(candidate_dir.name):
                continue
            try:
                projects.append(self.load(candidate_dir.name))
            except (ProjectNotFoundError, ProjectStateError):
                # A partial or manually damaged folder is not a resume option.
                continue
        return sorted(projects, key=lambda project: project.updated_at, reverse=True)

    def rename_project(self, project_id: str, display_name: str) -> ProjectState:
        """Change only the local project label while preserving source metadata."""

        with self._lock:
            project = self.load(project_id)
            self._require_idle_project(project)
            project.display_name = display_name
            self.save(project)
            return project

    def delete_project(self, project_id: str) -> None:
        """Delete exactly one validated project's local work and output directories."""

        with self._lock:
            project = self.load(project_id)
            self._require_idle_project(project)
            project_dir = self.project_dir(project_id)
            output_root = self._settings.output_dir.resolve()
            output_dir = (output_root / project_id).resolve()
            try:
                output_dir.relative_to(output_root)
            except ValueError as error:
                raise ProjectStateError("Project output path could not be resolved safely.") from error
            try:
                if output_dir.exists():
                    shutil.rmtree(output_dir)
                shutil.rmtree(project_dir)
            except OSError as error:
                raise ProjectStateError("Project files could not be deleted safely.") from error

    @staticmethod
    def _require_idle_project(project: ProjectState) -> None:
        operation = project.active_operation
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING} or (
            operation is not None and not operation.retryable
        ):
            raise ProjectStateError("Wait for the active local operation to finish before changing this project.")

    def recover_interrupted_projects(self) -> list[str]:
        """Make incomplete background work visibly retryable after a server restart."""

        if not self.work_dir.is_dir():
            return []

        recovered_ids: list[str] = []
        for candidate_dir in self.work_dir.iterdir():
            if not candidate_dir.is_dir() or not PROJECT_ID_PATTERN.fullmatch(candidate_dir.name):
                continue
            try:
                project = self.load(candidate_dir.name)
            except (ProjectNotFoundError, ProjectStateError):
                continue
            if project.status not in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
                continue

            project.status = ProjectStatus.FAILED
            project.error = (
                "The previous local operation was interrupted when the server stopped. "
                "Retry to continue from the last completed stage."
            )
            if project.active_operation is not None:
                project.active_operation.retryable = True
                project.active_operation.milestone = "Interrupted — retry continues from the last completed stage."
                project.active_operation.heartbeat_at = self._clock()
            self.save(project)
            recovered_ids.append(project.id)
        return recovered_ids


def write_json_atomic(path: Path, data: object) -> None:
    """Persist JSON without exposing a partially written project file."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(data, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    except OSError as error:
        raise ProjectStateError("Project state could not be saved safely.") from error
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink(missing_ok=True)


def _new_project_id() -> str:
    return secrets.token_hex(6)
