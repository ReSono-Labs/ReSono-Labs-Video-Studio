"""The single local HTTP application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import secrets
import shutil
import subprocess
from threading import Event, Lock, Thread
from typing import Annotated, AsyncIterator, Callable

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse

from .config import ConfigurationError, Settings, validate_startup
from .editorial import EditorialError, EditorialLedgerService
from .interview import InterviewError, InterviewService
from .media import MediaIntakeError, UploadTooLargeError, intake_video
from .narration import NarrationError, NarrationService
from .quality import QualityError, QualityService
from .models import (
    ActiveOperation,
    CandidateRevisionHistory,
    CandidateUpdate,
    ClipRequest,
    CreativeDirectionInput,
    DraftQueue,
    DraftQueueItem,
    DraftQueueItemStatus,
    DraftQueueRequest,
    EditorialBrief,
    EditorialNote,
    EditorialNoteCreate,
    EditorialNoteUpdate,
    InterviewDocument,
    InterviewModeInput,
    InterviewTurnInput,
    NarrationRequest,
    OperationKind,
    ProviderFailureCategory,
    ProviderFailureRecord,
    ProjectDeleteInput,
    ProjectRenameInput,
    ProjectSummary,
    ProjectState,
    ProjectStatus,
    Stage,
    utc_now,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore
from .render import ExportService, PreviewService, RenderError
from .revise import EditorialResolutionError, EditorialRevisionService
from .review import CandidateReviewService, ReviewError
from .select import SelectionError, SelectionService
from .transcribe import TranscriptionError, TranscriptionService


StartupValidator = Callable[[Settings], None]
FolderOpener = Callable[[Path], None]
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    settings: Settings | None = None,
    store: ProjectStore | None = None,
    startup_validator: StartupValidator = validate_startup,
    transcription_service: TranscriptionService | None = None,
    selection_service: SelectionService | None = None,
    preview_service: PreviewService | None = None,
    export_service: ExportService | None = None,
    review_service: CandidateReviewService | None = None,
    editorial_service: EditorialLedgerService | None = None,
    editorial_revision_service: EditorialRevisionService | None = None,
    narration_service: NarrationService | None = None,
    quality_service: QualityService | None = None,
    interview_service: InterviewService | None = None,
    folder_opener: FolderOpener | None = None,
) -> FastAPI:
    """Create the small local app without adding a separate frontend service."""

    resolved_settings = settings or Settings.from_environment()
    resolved_store = store or ProjectStore(resolved_settings)
    resolved_folder_opener = folder_opener or _open_local_folder
    resolved_transcription_service = transcription_service or TranscriptionService(resolved_store, resolved_settings)
    resolved_selection_service = selection_service or SelectionService(resolved_store, resolved_settings)
    resolved_preview_service = preview_service or PreviewService(resolved_store, resolved_settings)
    resolved_export_service = export_service or ExportService(resolved_store, resolved_settings)
    resolved_review_service = review_service or CandidateReviewService(resolved_store)
    resolved_editorial_service = editorial_service or EditorialLedgerService(resolved_store)
    resolved_editorial_revision_service = editorial_revision_service or EditorialRevisionService(
        resolved_store,
        resolved_settings,
        ledger_service=resolved_editorial_service,
    )
    resolved_narration_service = narration_service or NarrationService(
        resolved_store,
        resolved_settings,
        ledger_service=resolved_editorial_service,
    )
    resolved_quality_service = quality_service or QualityService(
        resolved_store,
        resolved_settings,
        ledger_service=resolved_editorial_service,
    )
    resolved_interview_service = interview_service or InterviewService(
        resolved_store,
        resolved_settings.gemini_director_model,
    )
    operation_lock = Lock()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        startup_validator(resolved_settings)
        resolved_store.recover_interrupted_projects()
        application.state.settings = resolved_settings
        application.state.project_store = resolved_store
        yield

    app = FastAPI(title="ReSono Labs Video Studio", docs_url=None, redoc_url=None, lifespan=lifespan)

    @app.get("/", response_class=FileResponse)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/assets/{asset_name}")
    def static_asset(asset_name: str) -> FileResponse:
        allowed_assets = {"app.js", "styles.css"}
        if asset_name not in allowed_assets:
            raise HTTPException(status_code=404, detail="Asset was not found.")
        return FileResponse(STATIC_DIR / asset_name, headers={"Cache-Control": "no-store"})

    @app.get("/api/projects", response_model=list[ProjectSummary])
    def list_projects() -> list[ProjectSummary]:
        """Safe local resume-picker data, not a project-management dashboard."""

        return [_project_summary(project) for project in resolved_store.list_projects()]

    @app.post("/api/projects", response_model=ProjectState, status_code=201)
    async def create_project(
        video: Annotated[UploadFile, File(description="One MP4, MOV, or MKV source video")],
        description: Annotated[str, Form()] = "",
    ) -> ProjectState:
        project_id, project_dir = resolved_store.create_project_directory()
        try:
            source = intake_video(
                video.file,
                video.filename,
                project_dir,
                resolved_settings.max_upload_bytes,
            )
            project = ProjectState(
                id=project_id,
                source=source,
                request=ClipRequest(description=description.strip()),
                status=ProjectStatus.READY,
                active_stage=None,
                completed_stages=[Stage.INTAKE],
            )
            resolved_store.save(project)
            return project
        except UploadTooLargeError as error:
            _discard_uninitialized_project(project_dir)
            raise HTTPException(status_code=413, detail=str(error)) from error
        except MediaIntakeError as error:
            _discard_uninitialized_project(project_dir)
            raise HTTPException(status_code=400, detail=str(error)) from error
        finally:
            await video.close()

    @app.get("/api/projects/{project_id}", response_model=ProjectState)
    def get_project(project_id: str) -> ProjectState:
        try:
            return resolved_store.load(project_id)
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.patch("/api/projects/{project_id}", response_model=ProjectState)
    def rename_project(project_id: str, rename: ProjectRenameInput) -> ProjectState:
        if not operation_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="Wait for the active local operation to finish before renaming a project.",
            )
        try:
            return resolved_store.rename_project(project_id, rename.name)
        except ProjectNotFoundError as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        except ProjectStateError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        finally:
            operation_lock.release()

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str, deletion: ProjectDeleteInput) -> dict[str, bool]:
        if not deletion.confirmed:
            raise HTTPException(status_code=400, detail="Confirm project deletion before continuing.")
        if not operation_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="Wait for the active local operation to finish before deleting a project.",
            )
        try:
            resolved_store.delete_project(project_id)
            return {"deleted": True}
        except ProjectNotFoundError as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        except ProjectStateError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        finally:
            operation_lock.release()

    @app.get("/api/projects/{project_id}/interview", response_model=InterviewDocument)
    def get_interview(project_id: str) -> InterviewDocument:
        try:
            return resolved_interview_service.load(project_id)
        except InterviewError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post("/api/projects/{project_id}/interview", response_model=InterviewDocument)
    def continue_interview(project_id: str, turn: InterviewTurnInput) -> InterviewDocument:
        try:
            return resolved_interview_service.respond(
                project_id,
                turn.message,
                use_web_research=turn.use_web_research,
            )
        except InterviewError as error:
            _persist_safe_provider_failure(
                resolved_store,
                project_id,
                operation="planning",
                model=resolved_settings.gemini_director_model,
                message=str(error),
            )
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.put("/api/projects/{project_id}/interview/mode", response_model=InterviewDocument)
    def set_interview_mode(project_id: str, mode: InterviewModeInput) -> InterviewDocument:
        try:
            return resolved_interview_service.set_mode(project_id, mode)
        except InterviewError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post("/api/projects/{project_id}/analyze", response_model=ProjectState, status_code=202)
    def start_transcription(project_id: str) -> ProjectState:
        """Run the next available local analysis stage in the one background thread."""

        try:
            interview = resolved_interview_service.load(project_id)
        except InterviewError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        if not interview.ready:
            raise HTTPException(
                status_code=409,
                detail="Finish the planning conversation before analyzing the source video.",
            )
        return _begin_analysis_operation(
            project_id,
            resolved_store,
            resolved_transcription_service,
            resolved_selection_service,
            resolved_preview_service,
            operation_lock,
        )

    @app.post(
        "/api/projects/{project_id}/operation/cancel",
        response_model=ProjectState,
        status_code=202,
    )
    def cancel_active_operation(project_id: str) -> ProjectState:
        """Request a cooperative stop at the next bounded local work boundary."""

        try:
            return resolved_store.request_operation_cancel(project_id)
        except ProjectNotFoundError as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        except ProjectStateError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post("/api/projects/{project_id}/retry", response_model=ProjectState, status_code=202)
    def retry_transcription(project_id: str) -> ProjectState:
        """Retry only the failed persisted stage without discarding completed work."""

        try:
            project = resolved_store.load(project_id)
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        if project.status is not ProjectStatus.FAILED or project.active_stage not in {
            Stage.TRANSCRIPTION,
            Stage.SELECTION,
            Stage.REFRAMING,
            Stage.PREVIEW,
            Stage.EXPORT,
        }:
            raise HTTPException(status_code=400, detail="There is no failed analysis stage to retry for this project.")
        if project.active_stage is Stage.EXPORT:
            return _begin_export_operation(project_id, resolved_export_service, operation_lock)
        return _begin_analysis_operation(
            project_id,
            resolved_store,
            resolved_transcription_service,
            resolved_selection_service,
            resolved_preview_service,
            operation_lock,
        )

    @app.patch("/api/projects/{project_id}/candidates/{candidate_id}", response_model=ProjectState, status_code=202)
    def update_candidate(project_id: str, candidate_id: str, update: CandidateUpdate) -> ProjectState:
        try:
            project, boundaries_changed = resolved_review_service.update(project_id, candidate_id, update)
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        except (ReviewError, ValueError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        if not boundaries_changed:
            return project
        return _begin_preview_operation(project_id, resolved_preview_service, operation_lock)

    @app.post("/api/projects/{project_id}/render", response_model=ProjectState, status_code=202)
    def start_export(project_id: str) -> ProjectState:
        return _begin_export_operation(project_id, resolved_export_service, operation_lock)

    @app.post("/api/projects/{project_id}/phase-two", response_model=ProjectState)
    def begin_phase_two(project_id: str) -> ProjectState:
        """Create only local editorial records for the clips the user kept."""

        try:
            project = resolved_store.load(project_id)
            kept_candidates = [candidate for candidate in project.candidates if candidate.decision.value == "keep"]
            if not kept_candidates:
                raise HTTPException(status_code=400, detail="Keep at least one clip before continuing to Phase 2.")
            for candidate in kept_candidates:
                resolved_editorial_service.initialize_candidate(project_id, candidate.id)
            return resolved_store.load(project_id)
        except HTTPException:
            raise
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get("/api/projects/{project_id}/editorial/brief", response_model=EditorialBrief)
    def get_editorial_brief(project_id: str) -> EditorialBrief:
        try:
            resolved_store.load(project_id)
            return resolved_editorial_service.load_brief(project_id)
        except EditorialError as error:
            if "has not been initialized" in str(error):
                return EditorialBrief()
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.patch("/api/projects/{project_id}/editorial/brief", response_model=EditorialBrief)
    def save_editorial_brief(project_id: str, brief: EditorialBrief) -> EditorialBrief:
        try:
            resolved_store.load(project_id)
            resolved_editorial_service.save_brief(project_id, brief)
            return brief
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/direction",
    )
    def get_creative_direction(project_id: str, candidate_id: str):  # type: ignore[no-untyped-def]
        try:
            return resolved_editorial_service.load_creative_direction(project_id, candidate_id)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get("/api/projects/{project_id}/editorial/direction")
    def get_shared_creative_direction(project_id: str):  # type: ignore[no-untyped-def]
        try:
            return resolved_editorial_service.load_shared_creative_direction(project_id)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.put("/api/projects/{project_id}/editorial/direction")
    def save_shared_creative_direction(
        project_id: str,
        direction: CreativeDirectionInput,
    ):  # type: ignore[no-untyped-def]
        try:
            return resolved_editorial_service.save_shared_creative_direction(project_id, direction)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.put(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/direction",
    )
    def save_creative_direction(
        project_id: str,
        candidate_id: str,
        direction: CreativeDirectionInput,
    ):  # type: ignore[no-untyped-def]
        try:
            return resolved_editorial_service.save_creative_direction(project_id, candidate_id, direction)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get("/api/projects/{project_id}/candidates/{candidate_id}/editorial/direction-context")
    def get_creative_direction_context(project_id: str, candidate_id: str) -> dict[str, object]:
        try:
            return resolved_editorial_service.creative_direction_context(project_id, candidate_id)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.delete(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/direction",
        status_code=204,
    )
    def delete_creative_direction_override(project_id: str, candidate_id: str) -> Response:
        try:
            resolved_editorial_service.delete_creative_direction_override(project_id, candidate_id)
            return Response(status_code=204)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/notes",
        response_model=CandidateRevisionHistory | None,
    )
    def get_editorial_notes(project_id: str, candidate_id: str) -> CandidateRevisionHistory | None:
        try:
            return resolved_editorial_service.load_history(project_id, candidate_id)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/notes",
        response_model=EditorialNote,
        status_code=201,
    )
    def create_editorial_note(project_id: str, candidate_id: str, note: EditorialNoteCreate) -> EditorialNote:
        try:
            return resolved_editorial_service.create_note(project_id, candidate_id, note)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.patch("/api/projects/{project_id}/editorial/notes/{note_id}", response_model=EditorialNote)
    def update_editorial_note(project_id: str, note_id: str, update: EditorialNoteUpdate) -> EditorialNote:
        try:
            return resolved_editorial_service.update_note(project_id, note_id, update)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.delete("/api/projects/{project_id}/editorial/notes/{note_id}", status_code=204)
    def delete_editorial_note(project_id: str, note_id: str) -> Response:
        try:
            resolved_editorial_service.delete_note(project_id, note_id)
            return Response(status_code=204)
        except EditorialError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.get("/api/projects/{project_id}/candidates/{candidate_id}/editorial/disclosure")
    def editorial_disclosure(project_id: str, candidate_id: str) -> dict[str, object]:
        """Describe the exact bounded upload before the user starts it."""

        try:
            disclosure = resolved_editorial_revision_service.disclosure(project_id, candidate_id)
            return {
                "candidate_id": disclosure.candidate_id,
                "version_id": disclosure.version_id,
                "context_kind": disclosure.context_kind,
                "source_start": disclosure.source_start,
                "source_end": disclosure.source_end,
                "duration_seconds": disclosure.duration_seconds,
                "note_count": disclosure.note_count,
                "window_count": disclosure.window_count,
                "max_window_seconds": disclosure.max_window_seconds,
                "windows": [
                    {
                        "id": window.id,
                        "index": window.index,
                        "count": window.count,
                        "source_start": window.source_start,
                        "source_end": window.source_end,
                        "duration_seconds": window.duration_seconds,
                    }
                    for window in disclosure.windows
                ],
            }
        except (EditorialResolutionError, EditorialError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/resolve",
        response_model=ProjectState,
        status_code=202,
    )
    def resolve_editorial_notes(project_id: str, candidate_id: str) -> ProjectState:
        """Run the separately clicked Gemini-plan and local-render operation."""

        return _begin_editorial_operation(
            project_id,
            candidate_id,
            resolved_editorial_revision_service,
            operation_lock,
        )

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/versions/{version_id}/approve",
        response_model=ProjectState,
        status_code=202,
    )
    def approve_editorial_version(project_id: str, candidate_id: str, version_id: str) -> ProjectState:
        """Render the user-approved improved preview at final local resolution."""

        return _begin_editorial_export_operation(
            project_id,
            candidate_id,
            version_id,
            resolved_editorial_revision_service,
            operation_lock,
        )

    @app.post("/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration/disclosure")
    def narration_disclosure(project_id: str, candidate_id: str, request: NarrationRequest) -> dict[str, object]:
        """Describe the bounded Gemini/natural-voice action before the user starts it."""

        try:
            disclosure = resolved_narration_service.disclosure(project_id, candidate_id, request)
            return {
                "candidate_id": disclosure.candidate_id,
                "version_id": disclosure.version_id,
                "source_start": disclosure.source_start,
                "source_end": disclosure.source_end,
                "duration_seconds": disclosure.duration_seconds,
                "use_current_research": disclosure.use_current_research,
                "tts_requests_per_speech_segment": disclosure.tts_requests_per_speech_segment,
            }
        except (NarrationError, EditorialError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration",
        response_model=ProjectState,
        status_code=202,
    )
    def create_narration_draft(project_id: str, candidate_id: str, request: NarrationRequest) -> ProjectState:
        """Run the separately clicked script → natural speech → local preview operation."""

        return _begin_narration_operation(
            project_id,
            candidate_id,
            request,
            resolved_narration_service,
            operation_lock,
        )

    @app.post(
        "/api/projects/{project_id}/editorial/drafts",
        response_model=ProjectState,
        status_code=202,
    )
    def create_draft_batch(project_id: str, request: DraftQueueRequest) -> ProjectState:
        """Auto-save has already happened; run the durable kept-clip queue sequentially."""

        return _begin_draft_queue_operation(
            project_id,
            request,
            resolved_store,
            resolved_editorial_service,
            resolved_narration_service,
            operation_lock,
        )

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration/resolve-failure",
        response_model=ProjectState,
        status_code=202,
    )
    def resolve_failed_narration_draft(project_id: str, candidate_id: str) -> ProjectState:
        """Resolve a saved failed plan from Review & export without returning to setup."""

        return _begin_failed_narration_resolution(
            project_id,
            candidate_id,
            resolved_store,
            resolved_editorial_service,
            resolved_narration_service,
            operation_lock,
        )

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration/{draft_id}/approve",
        response_model=ProjectState,
        status_code=202,
    )
    def approve_narration_draft(project_id: str, candidate_id: str, draft_id: str) -> ProjectState:
        """Create the 1080×1920 narrated output only after the user approves its draft."""

        return _begin_narration_export_operation(
            project_id,
            candidate_id,
            draft_id,
            resolved_narration_service,
            operation_lock,
        )

    @app.get("/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration/{draft_id}/learning")
    def narration_learning_record(project_id: str, candidate_id: str, draft_id: str) -> dict[str, object]:
        """Show the saved, plain-language learning from any pre-render correction."""

        try:
            return resolved_narration_service.learning_record(project_id, candidate_id, draft_id)
        except NarrationError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error

    @app.post(
        "/api/projects/{project_id}/candidates/{candidate_id}/editorial/narration/{draft_id}/quality",
        response_model=ProjectState,
        status_code=202,
    )
    def start_narration_visual_review(project_id: str, candidate_id: str, draft_id: str) -> ProjectState:
        """Run one user-started screenshot review without changing the draft."""

        return _begin_quality_operation(
            project_id,
            candidate_id,
            draft_id,
            resolved_quality_service,
            operation_lock,
        )

    @app.get("/media/{project_id}/{media_path:path}")
    def media(project_id: str, media_path: str) -> FileResponse:
        try:
            project_dir = resolved_store.project_dir(project_id)
        except ProjectNotFoundError as error:
            raise HTTPException(status_code=404, detail="Media was not found.") from error
        path = _allowed_media_path(project_dir, resolved_settings.output_dir, project_id, media_path)
        if path is None or not path.is_file():
            raise HTTPException(status_code=404, detail="Media was not found.")
        return FileResponse(path)

    @app.post("/api/projects/{project_id}/outputs/open-folder")
    def open_finished_output_folder(project_id: str) -> dict[str, bool]:
        """Open only this project's fixed local finished-output directory."""

        try:
            project = resolved_store.load(project_id)
        except (ProjectNotFoundError, ProjectStateError) as error:
            raise HTTPException(status_code=404, detail="Project was not found.") from error
        output_root = resolved_settings.output_dir.resolve()
        output_dir = (output_root / project.id).resolve()
        if output_dir.parent != output_root or not output_dir.is_dir():
            raise HTTPException(status_code=404, detail="The finished video folder is not available.")
        if not any(
            path.is_file() and path.suffix.casefold() == ".mp4" and not path.name.startswith(".")
            for path in output_dir.iterdir()
        ):
            raise HTTPException(status_code=404, detail="This project does not have a finished video yet.")
        try:
            resolved_folder_opener(output_dir)
        except OSError as error:
            raise HTTPException(
                status_code=500,
                detail="The local file browser could not open the finished video folder.",
            ) from error
        return {"opened": True}

    return app


def _discard_uninitialized_project(project_dir: Path) -> None:
    """Remove only the fresh directory created for an intake that never became a project."""

    if not (project_dir / "project.json").exists():
        shutil.rmtree(project_dir, ignore_errors=True)


def _begin_analysis_operation(
    project_id: str,
    store: ProjectStore,
    transcription_service: TranscriptionService,
    selection_service: SelectionService,
    preview_service: PreviewService,
    operation_lock: Lock,
) -> ProjectState:
    """Reserve one operation for the complete unfinished analysis chain."""

    if not operation_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="Another local analysis or render operation is already running. Wait for it to finish.",
        )

    try:
        existing_project = store.load(project_id)
        stage_service = _next_analysis_service(
            existing_project,
            transcription_service,
            selection_service,
            preview_service,
        )
        if stage_service is None:
            existing_project.status = ProjectStatus.REVIEW
            existing_project.active_stage = None
            existing_project.active_operation = None
            existing_project.error = None
            store.save(existing_project)
            operation_lock.release()
            return existing_project
        project, should_run = stage_service.begin(project_id)
    except ProjectNotFoundError as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except (ProjectStateError, TranscriptionError, SelectionError, RenderError) as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error

    operation_id = secrets.token_hex(6)
    stage, milestone = _analysis_milestone(stage_service)
    project.active_operation = ActiveOperation(
        id=operation_id,
        kind=OperationKind.ANALYSIS,
        stage=stage,
        milestone=milestone,
        completed_units=_analysis_completed_units(project),
        total_units=3,
    )
    project.status = ProjectStatus.RENDERING if stage in {Stage.REFRAMING, Stage.PREVIEW} else ProjectStatus.ANALYZING
    project.active_stage = stage
    project.error = None
    store.save(project)

    thread = Thread(
        target=_run_analysis_operation,
        args=(
            project_id,
            operation_id,
            stage_service,
            should_run,
            store,
            transcription_service,
            selection_service,
            preview_service,
            operation_lock,
        ),
        daemon=True,
        name=f"resono-analysis-{project_id}",
    )
    thread.start()
    return project


def _run_analysis_operation(
    project_id: str,
    operation_id: str,
    stage_service: TranscriptionService | SelectionService | PreviewService,
    should_run: bool,
    store: ProjectStore,
    transcription_service: TranscriptionService,
    selection_service: SelectionService,
    preview_service: PreviewService,
    operation_lock: Lock,
) -> None:
    heartbeat_stop = Event()
    heartbeat_thread = Thread(
        target=_run_operation_heartbeat,
        args=(project_id, operation_id, store, heartbeat_stop),
        daemon=True,
        name=f"resono-heartbeat-{project_id}",
    )
    heartbeat_thread.start()
    try:
        while True:
            if _operation_cancel_requested(store, project_id, operation_id):
                _mark_operation_cancelled(store, project_id, operation_id)
                return
            project = stage_service.run_started(project_id) if should_run else store.load(project_id)
            if project.status is ProjectStatus.FAILED:
                _mark_analysis_failure(store, project_id, operation_id)
                return
            if _operation_cancel_requested(store, project_id, operation_id):
                _mark_operation_cancelled(store, project_id, operation_id)
                return
            next_service = _next_analysis_service(
                project,
                transcription_service,
                selection_service,
                preview_service,
            )
            if next_service is None:
                completed = store.load(project_id)
                completed.status = ProjectStatus.REVIEW
                completed.active_stage = None
                completed.active_operation = None
                completed.error = None
                store.save(completed)
                return
            stage_service = next_service
            stage, milestone = _analysis_milestone(stage_service)
            _update_analysis_operation(
                store,
                project_id,
                operation_id,
                stage,
                milestone,
                _analysis_completed_units(project),
            )
            project, should_run = stage_service.begin(project_id)
            if project.status is ProjectStatus.FAILED:
                _mark_analysis_failure(store, project_id, operation_id)
                return
    except (TranscriptionError, SelectionError, RenderError, ProjectNotFoundError, ProjectStateError) as error:
        try:
            failed = store.load(project_id)
            failed.status = ProjectStatus.FAILED
            failed.error = str(error)
            if failed.active_operation is not None and failed.active_operation.id == operation_id:
                failed.active_operation.retryable = True
                failed.active_operation.milestone = str(error)
                failed.active_operation.heartbeat_at = utc_now()
                failed.active_stage = failed.active_operation.stage
            store.save(failed)
        except (ProjectNotFoundError, ProjectStateError):
            pass
    finally:
        heartbeat_stop.set()
        operation_lock.release()


def _next_analysis_service(
    project: ProjectState,
    transcription_service: TranscriptionService,
    selection_service: SelectionService,
    preview_service: PreviewService,
) -> TranscriptionService | SelectionService | PreviewService | None:
    if Stage.TRANSCRIPTION not in project.completed_stages:
        return transcription_service
    if Stage.SELECTION not in project.completed_stages or Stage.BOUNDARIES not in project.completed_stages:
        return selection_service
    if Stage.PREVIEW not in project.completed_stages:
        return preview_service
    return None


def _analysis_milestone(
    service: TranscriptionService | SelectionService | PreviewService,
) -> tuple[Stage, str]:
    if isinstance(service, TranscriptionService):
        return Stage.TRANSCRIPTION, "Checking speech and creating local word timings"
    if isinstance(service, SelectionService):
        return Stage.SELECTION, "Gemini is finding the strongest source-supported moments"
    return Stage.REFRAMING, "Framing and rendering review previews locally"


def _analysis_completed_units(project: ProjectState) -> int:
    completed = 0
    if Stage.TRANSCRIPTION in project.completed_stages:
        completed += 1
    if Stage.SELECTION in project.completed_stages and Stage.BOUNDARIES in project.completed_stages:
        completed += 1
    if Stage.PREVIEW in project.completed_stages:
        completed += 1
    return completed


def _update_analysis_operation(
    store: ProjectStore,
    project_id: str,
    operation_id: str,
    stage: Stage,
    milestone: str,
    completed_units: int,
) -> None:
    project = store.load(project_id)
    if project.active_operation is None or project.active_operation.id != operation_id:
        return
    project.active_operation.stage = stage
    project.active_operation.milestone = milestone
    project.active_operation.completed_units = completed_units
    project.active_operation.heartbeat_at = utc_now()
    project.active_stage = stage
    project.status = ProjectStatus.RENDERING if stage in {Stage.REFRAMING, Stage.PREVIEW} else ProjectStatus.ANALYZING
    store.save(project)


def _mark_analysis_failure(store: ProjectStore, project_id: str, operation_id: str) -> None:
    project = store.load(project_id)
    if project.active_operation is not None and project.active_operation.id == operation_id:
        project.active_operation.retryable = True
        project.active_operation.milestone = project.error or "Analysis needs attention. Retry continues from saved work."
        project.active_operation.heartbeat_at = utc_now()
        store.save(project)


def _operation_cancel_requested(
    store: ProjectStore,
    project_id: str,
    operation_id: str,
) -> bool:
    project = store.load(project_id)
    return (
        project.active_operation is not None
        and project.active_operation.id == operation_id
        and project.active_operation.cancel_requested
    )


def _mark_operation_cancelled(
    store: ProjectStore,
    project_id: str,
    operation_id: str,
) -> None:
    project = store.load(project_id)
    if project.active_operation is None or project.active_operation.id != operation_id:
        return
    project.status = ProjectStatus.FAILED
    project.error = "The local operation was cancelled. Retry to continue from saved work."
    project.active_stage = project.active_operation.stage
    project.active_operation.retryable = True
    project.active_operation.milestone = "Cancelled — retry continues from the last completed work unit."
    project.active_operation.heartbeat_at = utc_now()
    store.save(project)


def _run_operation_heartbeat(
    project_id: str,
    operation_id: str,
    store: ProjectStore,
    stop: Event,
) -> None:
    while not stop.wait(5):
        try:
            if not store.heartbeat(project_id, operation_id):
                return
        except (ProjectNotFoundError, ProjectStateError):
            return


def _begin_preview_operation(project_id: str, service: PreviewService, operation_lock: Lock) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin(project_id)
    except (ProjectNotFoundError, ProjectStateError, RenderError) as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(target=_run_stage_operation, args=(project_id, service, operation_lock), daemon=True, name=f"resono-preview-{project_id}").start()
    return project


def _begin_export_operation(project_id: str, service: ExportService, operation_lock: Lock) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, _should_run = service.begin(project_id)
    except (ProjectNotFoundError, ProjectStateError, RenderError) as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    Thread(target=_run_stage_operation, args=(project_id, service, operation_lock), daemon=True, name=f"resono-export-{project_id}").start()
    return project


def _begin_editorial_operation(
    project_id: str,
    candidate_id: str,
    service: EditorialRevisionService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin(project_id, candidate_id)
    except (ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except EditorialResolutionError as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(
        target=_run_editorial_operation,
        args=(project_id, candidate_id, service, operation_lock),
        daemon=True,
        name=f"resono-editorial-{project_id}-{candidate_id}",
    ).start()
    return project


def _run_stage_operation(project_id: str, service: PreviewService | ExportService, operation_lock: Lock) -> None:
    try:
        service.run_started(project_id)
    finally:
        operation_lock.release()


def _run_editorial_operation(
    project_id: str,
    candidate_id: str,
    service: EditorialRevisionService,
    operation_lock: Lock,
) -> None:
    try:
        service.run_started(project_id, candidate_id)
    finally:
        operation_lock.release()


def _begin_editorial_export_operation(
    project_id: str,
    candidate_id: str,
    version_id: str,
    service: EditorialRevisionService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin_final_export(project_id, candidate_id, version_id)
    except (ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except EditorialResolutionError as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(
        target=_run_editorial_export_operation,
        args=(project_id, candidate_id, version_id, service, operation_lock),
        daemon=True,
        name=f"resono-editorial-export-{project_id}-{candidate_id}",
    ).start()
    return project


def _run_editorial_export_operation(
    project_id: str,
    candidate_id: str,
    version_id: str,
    service: EditorialRevisionService,
    operation_lock: Lock,
) -> None:
    try:
        service.run_final_export(project_id, candidate_id, version_id)
    finally:
        operation_lock.release()


def _begin_draft_queue_operation(
    project_id: str,
    request: DraftQueueRequest,
    store: ProjectStore,
    editorial_service: EditorialLedgerService,
    narration_service: NarrationService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project = store.load(project_id)
        selected = project.editorial.selected_candidate_ids if project.editorial is not None else []
        candidate_ids = request.candidate_ids or selected
        if not candidate_ids:
            raise HTTPException(status_code=400, detail="Keep at least one clip before creating drafts.")
        if any(candidate_id not in selected for candidate_id in candidate_ids):
            raise HTTPException(status_code=400, detail="Drafts can be created only for kept clips.")

        items: list[DraftQueueItem] = []
        for candidate_id in candidate_ids:
            history = editorial_service.load_history(project_id, candidate_id)
            has_draft = bool(history and history.versions and history.versions[-1].narration_drafts)
            items.append(DraftQueueItem(
                candidate_id=candidate_id,
                status=DraftQueueItemStatus.DRAFT_READY if has_draft else DraftQueueItemStatus.WAITING,
            ))
        if all(item.status is DraftQueueItemStatus.DRAFT_READY for item in items):
            operation_lock.release()
            return project

        operation_id = secrets.token_hex(6)
        project.draft_queue = DraftQueue(
            id=operation_id,
            voice=request.voice,
            delivery_style=request.delivery_style,
            items=items,
        )
        project.active_operation = ActiveOperation(
            id=operation_id,
            kind=OperationKind.DRAFTS,
            stage=Stage.NARRATION,
            milestone="Preparing the first kept clip",
            completed_units=sum(item.status is DraftQueueItemStatus.DRAFT_READY for item in items),
            total_units=len(items),
        )
        project.status = ProjectStatus.REVIEW
        project.active_stage = None
        project.active_candidate_id = None
        project.error = None
        store.save(project)
    except HTTPException:
        operation_lock.release()
        raise
    except (EditorialError, ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error

    Thread(
        target=_run_draft_queue_operation,
        args=(
            project_id,
            operation_id,
            store,
            editorial_service,
            narration_service,
            operation_lock,
        ),
        daemon=True,
        name=f"resono-drafts-{project_id}",
    ).start()
    return project


def _run_draft_queue_operation(
    project_id: str,
    operation_id: str,
    store: ProjectStore,
    editorial_service: EditorialLedgerService,
    narration_service: NarrationService,
    operation_lock: Lock,
) -> None:
    heartbeat_stop = Event()
    Thread(
        target=_run_operation_heartbeat,
        args=(project_id, operation_id, store, heartbeat_stop),
        daemon=True,
        name=f"resono-draft-heartbeat-{project_id}",
    ).start()
    try:
        while True:
            if _operation_cancel_requested(store, project_id, operation_id):
                _mark_operation_cancelled(store, project_id, operation_id)
                return
            project = store.load(project_id)
            queue = project.draft_queue
            if queue is None or queue.id != operation_id:
                return
            item = next((entry for entry in queue.items if entry.status is DraftQueueItemStatus.WAITING), None)
            if item is None:
                project.status = ProjectStatus.REVIEW
                project.active_stage = None
                project.active_candidate_id = None
                project.active_operation = None
                project.error = None
                queue.updated_at = utc_now()
                store.save(project)
                return

            item.status = DraftQueueItemStatus.CREATING
            item.error = None
            queue.updated_at = utc_now()
            completed = sum(
                entry.status in {DraftQueueItemStatus.DRAFT_READY, DraftQueueItemStatus.FAILED}
                for entry in queue.items
            )
            if project.active_operation is not None and project.active_operation.id == operation_id:
                project.active_operation.candidate_id = item.candidate_id
                project.active_operation.stage = Stage.NARRATION
                project.active_operation.completed_units = completed
                project.active_operation.milestone = (
                    f"Creating draft {completed + 1} of {len(queue.items)}"
                )
                project.active_operation.heartbeat_at = utc_now()
            store.save(project)

            error_message: str | None = None
            try:
                context = editorial_service.creative_direction_context(project_id, item.candidate_id)
                direction = context["direction"]
                if not getattr(direction, "narration_enabled", True):
                    raise NarrationError(
                        "Narration is off. Add a precise visual change before creating a visual-only draft."
                    )
                request = NarrationRequest(
                    voice=queue.voice,
                    delivery_style=queue.delivery_style,
                    use_current_research=getattr(direction, "use_current_research", False),
                    audience=getattr(direction, "audience", ""),
                    extra_direction=getattr(direction, "narration_direction", ""),
                    text_direction=(
                        getattr(direction, "text_direction", "")
                        if getattr(direction, "text_enabled", True)
                        else "Do not add an on-screen text treatment for this draft."
                    ),
                )
                _started, should_run = narration_service.begin(project_id, item.candidate_id, request)
                result = narration_service.run_started(project_id, item.candidate_id, request) if should_run else store.load(project_id)
                if result.last_error_candidate_id == item.candidate_id and result.error:
                    error_message = result.error
            except (NarrationError, EditorialError, ProjectNotFoundError, ProjectStateError) as error:
                error_message = str(error)

            project = store.load(project_id)
            queue = project.draft_queue
            if queue is None or queue.id != operation_id:
                return
            stored_item = next(entry for entry in queue.items if entry.candidate_id == item.candidate_id)
            stored_item.status = DraftQueueItemStatus.FAILED if error_message else DraftQueueItemStatus.DRAFT_READY
            stored_item.error = error_message
            queue.updated_at = utc_now()
            project.status = ProjectStatus.REVIEW
            project.active_stage = None
            project.active_candidate_id = None
            if project.active_operation is not None and project.active_operation.id == operation_id:
                project.active_operation.completed_units = sum(
                    entry.status in {DraftQueueItemStatus.DRAFT_READY, DraftQueueItemStatus.FAILED}
                    for entry in queue.items
                )
                project.active_operation.heartbeat_at = utc_now()
            store.save(project)
    except (ProjectNotFoundError, ProjectStateError):
        return
    finally:
        heartbeat_stop.set()
        operation_lock.release()


def _begin_narration_operation(
    project_id: str,
    candidate_id: str,
    request: NarrationRequest,
    service: NarrationService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin(project_id, candidate_id, request)
    except (ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except NarrationError as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(
        target=_run_narration_operation,
        args=(project_id, candidate_id, request, service, operation_lock),
        daemon=True,
        name=f"resono-narration-{project_id}-{candidate_id}",
    ).start()
    return project


def _begin_failed_narration_resolution(
    project_id: str,
    candidate_id: str,
    store: ProjectStore,
    editorial_service: EditorialLedgerService,
    service: NarrationService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project = store.load(project_id)
        queue = project.draft_queue
        item = (
            next((entry for entry in queue.items if entry.candidate_id == candidate_id), None)
            if queue is not None
            else None
        )
        if item is None or item.status is not DraftQueueItemStatus.FAILED:
            raise HTTPException(status_code=400, detail="This clip does not have a failed draft to resolve.")
        context = editorial_service.creative_direction_context(project_id, candidate_id)
        direction = context["direction"]
        if not getattr(direction, "narration_enabled", True):
            raise HTTPException(status_code=400, detail="The saved failed draft does not have narration enabled.")
        request = NarrationRequest(
            voice=queue.voice,
            delivery_style=queue.delivery_style,
            use_current_research=getattr(direction, "use_current_research", False),
            audience=getattr(direction, "audience", ""),
            extra_direction=getattr(direction, "narration_direction", ""),
            text_direction=(
                getattr(direction, "text_direction", "")
                if getattr(direction, "text_enabled", True)
                else "Do not add an on-screen text treatment for this draft."
            ),
        )
        project, should_run = service.begin(project_id, candidate_id, request)
        if not should_run:
            operation_lock.release()
            return project
        operation_id = secrets.token_hex(6)
        project.active_operation = ActiveOperation(
            id=operation_id,
            kind=OperationKind.DRAFTS,
            stage=Stage.NARRATION,
            milestone="Preparing the saved failed draft for resolution",
            candidate_id=candidate_id,
        )
        queue = project.draft_queue
        if queue is not None:
            stored_item = next(entry for entry in queue.items if entry.candidate_id == candidate_id)
            stored_item.status = DraftQueueItemStatus.CREATING
            stored_item.error = None
            queue.updated_at = utc_now()
            store.save(project)
    except HTTPException:
        operation_lock.release()
        raise
    except (EditorialError, NarrationError, ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    Thread(
        target=_run_failed_narration_resolution,
        args=(project_id, candidate_id, operation_id, request, service, store, operation_lock),
        daemon=True,
        name=f"resono-narration-resolution-{project_id}-{candidate_id}",
    ).start()
    return project


def _run_failed_narration_resolution(
    project_id: str,
    candidate_id: str,
    operation_id: str,
    request: NarrationRequest,
    service: NarrationService,
    store: ProjectStore,
    operation_lock: Lock,
) -> None:
    heartbeat_stop = Event()
    Thread(
        target=_run_operation_heartbeat,
        args=(project_id, operation_id, store, heartbeat_stop),
        daemon=True,
        name=f"resono-narration-resolution-heartbeat-{project_id}",
    ).start()
    try:
        result = service.run_started(
            project_id,
            candidate_id,
            request,
            resolve_failed_plan=True,
            progress=lambda milestone: _update_narration_resolution_operation(
                store,
                project_id,
                operation_id,
                milestone,
            ),
        )
        project = store.load(project_id)
        queue = project.draft_queue
        if queue is not None:
            item = next((entry for entry in queue.items if entry.candidate_id == candidate_id), None)
            if item is not None:
                item.status = (
                    DraftQueueItemStatus.FAILED
                    if result.last_error_candidate_id == candidate_id and result.error
                    else DraftQueueItemStatus.DRAFT_READY
                )
                item.error = result.error if item.status is DraftQueueItemStatus.FAILED else None
                queue.updated_at = utc_now()
        if project.active_operation is not None and project.active_operation.id == operation_id:
            project.active_operation = None
        store.save(project)
    finally:
        heartbeat_stop.set()
        operation_lock.release()


def _update_narration_resolution_operation(
    store: ProjectStore,
    project_id: str,
    operation_id: str,
    milestone: str,
) -> None:
    project = store.load(project_id)
    if project.active_operation is None or project.active_operation.id != operation_id:
        return
    project.active_operation.milestone = milestone
    project.active_operation.heartbeat_at = utc_now()
    project.active_operation.current_unit = milestone
    store.save(project)


def _run_narration_operation(
    project_id: str,
    candidate_id: str,
    request: NarrationRequest,
    service: NarrationService,
    operation_lock: Lock,
) -> None:
    try:
        service.run_started(project_id, candidate_id, request)
    finally:
        operation_lock.release()


def _begin_narration_export_operation(
    project_id: str,
    candidate_id: str,
    draft_id: str,
    service: NarrationService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin_final_export(project_id, candidate_id, draft_id)
    except (ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except NarrationError as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(
        target=_run_narration_export_operation,
        args=(project_id, candidate_id, draft_id, service, operation_lock),
        daemon=True,
        name=f"resono-narration-export-{project_id}-{candidate_id}",
    ).start()
    return project


def _run_narration_export_operation(
    project_id: str,
    candidate_id: str,
    draft_id: str,
    service: NarrationService,
    operation_lock: Lock,
) -> None:
    try:
        service.run_final_export(project_id, candidate_id, draft_id)
    finally:
        operation_lock.release()


def _begin_quality_operation(
    project_id: str,
    candidate_id: str,
    draft_id: str,
    service: QualityService,
    operation_lock: Lock,
) -> ProjectState:
    if not operation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another local operation is already running. Wait for it to finish.")
    try:
        project, should_run = service.begin(project_id, candidate_id, draft_id)
    except (ProjectNotFoundError, ProjectStateError) as error:
        operation_lock.release()
        raise HTTPException(status_code=404, detail="Project was not found.") from error
    except QualityError as error:
        operation_lock.release()
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not should_run:
        operation_lock.release()
        return project
    Thread(
        target=_run_quality_operation,
        args=(project_id, candidate_id, draft_id, service, operation_lock),
        daemon=True,
        name=f"resono-quality-{project_id}-{candidate_id}",
    ).start()
    return project


def _run_quality_operation(
    project_id: str,
    candidate_id: str,
    draft_id: str,
    service: QualityService,
    operation_lock: Lock,
) -> None:
    try:
        service.run_started(project_id, candidate_id, draft_id)
    finally:
        operation_lock.release()


def _project_summary(project: ProjectState) -> ProjectSummary:
    """Map full local state to the intentionally tiny project-home contract."""

    kept_count = sum(candidate.decision.value == "keep" for candidate in project.candidates)
    editorial_count = len(project.editorial.selected_candidate_ids) if project.editorial is not None else 0
    return ProjectSummary(
        id=project.id,
        display_name=project.display_name or project.source.original_name,
        source_name=project.source.original_name,
        created_at=project.created_at,
        updated_at=project.updated_at,
        status=project.status,
        candidate_count=len(project.candidates),
        kept_candidate_count=kept_count,
        editorial_candidate_count=editorial_count,
    )


def _open_local_folder(path: Path) -> None:
    """Launch the Linux file browser for one already-validated local directory."""

    executable = shutil.which("xdg-open")
    if executable is None:
        raise OSError("xdg-open is unavailable")
    subprocess.Popen(
        [executable, str(path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def _persist_safe_provider_failure(
    store: ProjectStore,
    project_id: str,
    *,
    operation: str,
    model: str,
    message: str,
    candidate_id: str | None = None,
) -> None:
    """Save only a fixed diagnostic category; never persist provider request details."""

    lowered = message.casefold()
    if "gemini" not in lowered and "api_key" not in lowered:
        return
    quota = "quota" in lowered or "rate-limit" in lowered
    authentication = "api_key" in lowered or "api key" in lowered
    try:
        project = store.load(project_id)
        project.last_provider_failure = ProviderFailureRecord(
            operation=operation,
            candidate_id=candidate_id,
            model=model,
            http_status=429 if quota else 401 if authentication else None,
            category=(
                ProviderFailureCategory.QUOTA_OR_RATE_LIMIT
                if quota
                else ProviderFailureCategory.AUTHENTICATION
                if authentication
                else ProviderFailureCategory.PROVIDER_UNAVAILABLE
            ),
        )
        store.save(project)
    except (ProjectNotFoundError, ProjectStateError):
        return


def _allowed_media_path(project_dir: Path, output_dir: Path, project_id: str, media_path: str) -> Path | None:
    if media_path == "source":
        source_files = [path for path in project_dir.glob("source.*") if path.is_file()]
        return source_files[0].resolve() if len(source_files) == 1 else None
    if media_path.startswith("previews/") and media_path.count("/") == 1:
        candidate = (project_dir / media_path).resolve()
        return candidate if candidate.parent == (project_dir / "previews").resolve() else None
    if media_path.startswith("outputs/") and media_path.count("/") == 1:
        candidate = (output_dir / project_id / media_path.removeprefix("outputs/")).resolve()
        return candidate if candidate.parent == (output_dir / project_id).resolve() else None
    if media_path.startswith("editorial/previews/") and media_path.count("/") == 2:
        candidate = (project_dir / media_path).resolve()
        return candidate if candidate.parent == (project_dir / "editorial" / "previews").resolve() else None
    if media_path.startswith("editorial/narration/") and media_path.count("/") == 2:
        candidate = (project_dir / media_path).resolve()
        return candidate if candidate.parent == (project_dir / "editorial" / "narration").resolve() else None
    if media_path.startswith("editorial/quality/") and media_path.endswith(".jpg"):
        candidate = (project_dir / media_path).resolve()
        quality_dir = (project_dir / "editorial" / "quality").resolve()
        return candidate if quality_dir in candidate.parents else None
    return None


app = create_app()
