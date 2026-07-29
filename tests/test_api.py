from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from resono_clipper.app import create_app
from resono_clipper.media import UploadTooLargeError
from resono_clipper.models import (
    ActiveOperation,
    CandidateDecision,
    ClipCandidate,
    OperationKind,
    ProjectStatus,
    ScoreDimensions,
    Stage,
)
from resono_clipper.projects import ProjectStore

from .conftest import project_state, source_info


def test_index_serves_the_local_page(settings) -> None:
    app = create_app(settings=settings, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "Your video projects" in response.text
    assert "New video" in response.text
    assert "Select moments from your original video" in response.text
    assert "Plan what this video should accomplish" in response.text
    assert "Choose how your drafts should be made" in response.text
    assert "Review and finish your video drafts" in response.text
    assert "Create video drafts" in response.text
    assert "Refresh projects" not in response.text
    assert "Project plan" not in response.text
    assert response.text.count('id="create-narration"') == 1
    assert 'id="create-all-assisted"' not in response.text
    assert "These are raw excerpts from your upload." in response.text

    with TestClient(app) as client:
        script = client.get("/assets/app.js")

    assert script.status_code == 200
    assert "Finish planning to analyze" in script.text
    assert "Gemini did not find a complete moment to suggest" in script.text
    assert "Resolve with Gemini" in script.text
    assert "editorial/narration/resolve-failure" in script.text
    assert "Open finished video folder" in script.text
    assert "Download finished video" not in script.text
    assert "Rename this project" in script.text
    assert "Delete project" in script.text
    assert "This cannot be undone." in script.text


def test_analyze_rejects_a_planning_interview_that_is_not_ready(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    original = project_state(project_id)
    store.save(original)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.post(f"/api/projects/{project_id}/analyze")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Finish the planning conversation before analyzing the source video."
    )
    project = store.load(project_id)
    assert project.active_operation is None
    assert project.completed_stages == original.completed_stages


def test_project_home_lists_safe_local_summaries(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.source.original_name = "Saved walkthrough.mp4"
    store.save(project)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.get("/api/projects")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": project_id,
            "display_name": "Saved walkthrough.mp4",
            "source_name": "Saved walkthrough.mp4",
            "created_at": project.created_at.isoformat().replace("+00:00", "Z"),
            "updated_at": project.updated_at.isoformat().replace("+00:00", "Z"),
            "status": "ready",
            "candidate_count": 0,
            "kept_candidate_count": 0,
            "editorial_candidate_count": 0,
        }
    ]


def test_project_rename_persists_a_separate_display_name(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    original_source_name = project.source.original_name
    source_path = project_dir / project.source.working_path
    source_path.write_bytes(b"source bytes")
    store.save(project)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.patch(
            f"/api/projects/{project_id}",
            json={"name": "  Product   Demo  "},
        )
        summary = client.get("/api/projects").json()[0]

    assert response.status_code == 200
    assert response.json()["display_name"] == "Product Demo"
    assert response.json()["source"]["original_name"] == original_source_name
    assert summary["display_name"] == "Product Demo"
    assert summary["source_name"] == original_source_name
    assert source_path.read_bytes() == b"source bytes"


def test_project_delete_requires_confirmation_and_removes_only_target_files(settings) -> None:
    store = ProjectStore(settings)
    target_id, target_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    other_id, other_dir = store.create_project_directory(id_factory=lambda: "abcdef123457")
    store.save(project_state(target_id))
    store.save(project_state(other_id))
    (target_dir / "source.mp4").write_bytes(b"target")
    (other_dir / "source.mp4").write_bytes(b"other")
    target_output = settings.output_dir / target_id
    other_output = settings.output_dir / other_id
    target_output.mkdir(parents=True)
    other_output.mkdir(parents=True)
    (target_output / "final.mp4").write_bytes(b"target output")
    (other_output / "final.mp4").write_bytes(b"other output")
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        rejected = client.request(
            "DELETE",
            f"/api/projects/{target_id}",
            json={"confirmed": False},
        )
        assert rejected.status_code == 400
        assert target_dir.is_dir()
        assert target_output.is_dir()
        deleted = client.request(
            "DELETE",
            f"/api/projects/{target_id}",
            json={"confirmed": True},
        )
        remaining = client.get("/api/projects").json()

    assert target_dir.is_dir() is False
    assert target_output.exists() is False
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert [project["id"] for project in remaining] == [other_id]
    assert other_dir.is_dir()
    assert other_output.is_dir()


def test_project_management_rejects_active_work_and_caller_paths(settings) -> None:
    store = ProjectStore(settings)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
        project = project_state(project_id)
        project.status = ProjectStatus.ANALYZING
        project.active_stage = Stage.SELECTION
        project.active_operation = ActiveOperation(
            id="c" * 12,
            kind=OperationKind.ANALYSIS,
            stage=Stage.SELECTION,
            milestone="Gemini is analyzing the source",
        )
        store.save(project)
        rename = client.patch(
            f"/api/projects/{project_id}",
            json={"name": "Should not change"},
        )
        deletion = client.request(
            "DELETE",
            f"/api/projects/{project_id}",
            json={"confirmed": True},
        )
        caller_path = client.request(
            "DELETE",
            f"/api/projects/{project_id}",
            json={"confirmed": True, "path": "/tmp/not-allowed"},
        )

    assert rename.status_code == 409
    assert deletion.status_code == 409
    assert caller_path.status_code == 422
    assert store.load(project_id).display_name is None
    assert project_dir.is_dir()


def test_finished_output_folder_action_uses_only_the_fixed_project_directory(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    output_dir = settings.output_dir / project_id
    output_dir.mkdir(parents=True)
    (output_dir / "finished.mp4").write_bytes(b"finished video")
    opened = []
    app = create_app(
        settings=settings,
        store=store,
        folder_opener=lambda path: opened.append(path),
        startup_validator=lambda _settings: None,
    )

    with TestClient(app) as client:
        response = client.post(f"/api/projects/{project_id}/outputs/open-folder")

    assert response.status_code == 200
    assert response.json() == {"opened": True}
    assert opened == [output_dir.resolve()]


def test_finished_output_folder_action_rejects_a_project_without_a_final_video(settings) -> None:
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    opened = []
    app = create_app(
        settings=settings,
        store=store,
        folder_opener=lambda path: opened.append(path),
        startup_validator=lambda _settings: None,
    )

    with TestClient(app) as client:
        response = client.post(f"/api/projects/{project_id}/outputs/open-folder")

    assert response.status_code == 404
    assert opened == []


def test_active_operation_cancel_endpoint_only_sets_a_durable_cooperative_request(settings) -> None:
    store = ProjectStore(settings)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
        project = project_state(project_id)
        project.status = ProjectStatus.RENDERING
        project.active_stage = Stage.PREVIEW
        project.active_operation = ActiveOperation(
            id="b" * 12,
            kind=OperationKind.ANALYSIS,
            stage=Stage.PREVIEW,
            milestone="Rendering bounded preview work",
            total_units=5,
            current_unit="clip-01 framing window 2/4",
        )
        store.save(project)
        response = client.post(f"/api/projects/{project_id}/operation/cancel")

    assert response.status_code == 202
    operation = response.json()["active_operation"]
    assert operation["cancel_requested"] is True
    assert operation["current_unit"] == "clip-01 framing window 2/4"
    assert store.load(project_id).status is ProjectStatus.RENDERING


def test_active_operation_cancel_rejects_an_already_stopped_retryable_operation(settings) -> None:
    store = ProjectStore(settings)
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
        project = project_state(project_id)
        project.status = ProjectStatus.FAILED
        project.active_stage = Stage.PREVIEW
        project.active_operation = ActiveOperation(
            id="b" * 12,
            kind=OperationKind.ANALYSIS,
            stage=Stage.PREVIEW,
            milestone="Interrupted — retry continues from saved work.",
            retryable=True,
        )
        store.save(project)
        response = client.post(f"/api/projects/{project_id}/operation/cancel")

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The local operation is not running. Use retry to continue from saved work."
    )


def test_planning_failure_persists_only_a_safe_provider_category(settings, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    store = ProjectStore(settings)
    project_id, _ = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.post(
            f"/api/projects/{project_id}/interview",
            json={"message": "Help me choose an audience."},
        )

    assert response.status_code == 400
    failure = store.load(project_id).last_provider_failure
    assert failure is not None
    assert failure.operation == "planning"
    assert failure.category.value == "authentication"
    assert failure.http_status == 401


def test_narration_api_exposes_disclosure_draft_and_approval_actions(settings) -> None:
    calls: list[tuple[str, object]] = []

    class FakeNarrationService:
        def disclosure(self, project_id, candidate_id, request):
            calls.append(("disclosure", request))
            assert (project_id, candidate_id) == ("abcdef123456", "clip-01")
            return SimpleNamespace(
                candidate_id=candidate_id,
                version_id="clip-01-v1",
                source_start=10.0,
                source_end=50.0,
                duration_seconds=40.0,
                use_current_research=request.use_current_research,
                tts_requests_per_speech_segment=1,
            )

        def begin(self, project_id, candidate_id, request):
            calls.append(("begin", request))
            return project_state(project_id), False

        def begin_final_export(self, project_id, candidate_id, draft_id):
            calls.append(("approve", draft_id))
            return project_state(project_id), False

        def learning_record(self, project_id, candidate_id, draft_id):
            calls.append(("learning", draft_id))
            return {
                "available": True,
                "outcome": "accepted_for_render",
                "initial_prompt": "Use the saved images.",
                "attempts": [{"plan_attempt": 1, "local_gate_failure": "Beat was too long."}],
            }

    app = create_app(
        settings=settings,
        narration_service=FakeNarrationService(),
        startup_validator=lambda _settings: None,
    )

    with TestClient(app) as client:
        disclosure = client.post(
            "/api/projects/abcdef123456/candidates/clip-01/editorial/narration/disclosure",
            json={"voice": "Kore", "delivery_style": "clear_confident", "use_current_research": True},
        )
        draft = client.post(
            "/api/projects/abcdef123456/candidates/clip-01/editorial/narration",
            json={"voice": "Kore", "delivery_style": "clear_confident"},
        )
        approval = client.post(
            "/api/projects/abcdef123456/candidates/clip-01/editorial/narration/narration-1/approve"
        )
        learning = client.get(
            "/api/projects/abcdef123456/candidates/clip-01/editorial/narration/narration-1/learning"
        )

    assert disclosure.status_code == 200
    assert disclosure.json()["version_id"] == "clip-01-v1"
    assert disclosure.json()["use_current_research"] is True
    assert disclosure.json()["tts_requests_per_speech_segment"] == 1
    assert draft.status_code == 202 and draft.json()["id"] == "abcdef123456"
    assert approval.status_code == 202 and approval.json()["id"] == "abcdef123456"
    assert learning.status_code == 200 and learning.json()["outcome"] == "accepted_for_render"
    assert [name for name, _value in calls] == ["disclosure", "begin", "approve", "learning"]


def test_project_endpoint_creates_and_loads_project(settings, monkeypatch) -> None:
    def fake_intake(file_object, _original_name, project_dir, _max_upload_bytes):
        (project_dir / "source.mp4").write_bytes(file_object.read())
        return source_info()

    monkeypatch.setattr("resono_clipper.app.intake_video", fake_intake)
    app = create_app(settings=settings, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        create_response = client.post(
            "/api/projects",
            files={"video": ("fixture.mp4", b"fixture bytes", "video/mp4")},
            data={"description": "Find concise product explanations."},
        )
        project = create_response.json()
        get_response = client.get(f"/api/projects/{project['id']}")

    assert create_response.status_code == 201
    assert project["request"]["description"] == "Find concise product explanations."
    assert get_response.status_code == 200
    assert get_response.json()["source"]["sha256"] == "a" * 64


def test_project_endpoint_reports_oversized_upload(settings, monkeypatch) -> None:
    def fake_intake(*_args, **_kwargs):
        raise UploadTooLargeError("Video is larger than the local upload limit of 2.0 GiB.")

    monkeypatch.setattr("resono_clipper.app.intake_video", fake_intake)
    app = create_app(settings=settings, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        response = client.post(
            "/api/projects",
            files={"video": ("fixture.mp4", b"fixture bytes", "video/mp4")},
        )

    assert response.status_code == 413
    assert "upload limit" in response.json()["detail"]
    assert not list(settings.work_dir.iterdir())


def test_local_editorial_api_persists_notes_and_serves_the_source(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.candidates = [
        ClipCandidate(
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
            preview_path="previews/clip-01.mp4",
        )
    ]
    store.save(project)
    (project_dir / "source.mp4").write_bytes(b"source bytes")
    previews = project_dir / "previews"
    previews.mkdir(exist_ok=True)
    (previews / "clip-01.mp4").write_bytes(b"preview bytes")
    app = create_app(settings=settings, store=store, startup_validator=lambda _settings: None)

    with TestClient(app) as client:
        source_response = client.get(f"/media/{project_id}/source")
        brief_response = client.get(f"/api/projects/{project_id}/editorial/brief")
        saved_brief = client.patch(
            f"/api/projects/{project_id}/editorial/brief",
            json={"audience": "Property buyers", "platforms": ["TikTok"]},
        )
        phase_two_without_keep = client.post(f"/api/projects/{project_id}/phase-two")
        kept = client.patch(
            f"/api/projects/{project_id}/candidates/clip-01",
            json={"decision": "keep"},
        )
        phase_two = client.post(f"/api/projects/{project_id}/phase-two")
        shared_direction = client.put(
            f"/api/projects/{project_id}/editorial/direction",
            json={
                "audience": "Shared audience",
                "narration_enabled": True,
                "text_enabled": True,
                "narration_direction": "Use this for every clip.",
                "text_direction": "",
                "use_current_research": False,
            },
        )
        direction = client.put(
            f"/api/projects/{project_id}/candidates/clip-01/editorial/direction",
            json={
                "audience": "Estate-sale owners",
                "narration_enabled": True,
                "text_enabled": True,
                "narration_direction": "Keep the explanation direct.",
                "text_direction": "Highlight the result, not every word.",
                "use_current_research": False,
            },
        )
        saved_direction = client.get(f"/api/projects/{project_id}/candidates/clip-01/editorial/direction")
        direction_context = client.get(
            f"/api/projects/{project_id}/candidates/clip-01/editorial/direction-context"
        )
        no_notes_response = client.get(f"/api/projects/{project_id}/candidates/clip-01/editorial/notes")
        created = client.post(
            f"/api/projects/{project_id}/candidates/clip-01/editorial/notes",
            json={
                "intent": "clarify_hook",
                "source_time": 15,
                "candidate_time": 5,
                "text": "Open with the property reveal.",
                "ready": True,
            },
        )
        note_id = created.json()["id"]
        disclosure = client.get(
            f"/api/projects/{project_id}/candidates/clip-01/editorial/disclosure"
        )
        history = client.get(f"/api/projects/{project_id}/candidates/clip-01/editorial/notes")
        updated = client.patch(
            f"/api/projects/{project_id}/editorial/notes/{note_id}",
            json={"ready": False},
        )
        deleted = client.delete(f"/api/projects/{project_id}/editorial/notes/{note_id}")

    assert source_response.status_code == 200
    assert source_response.content == b"source bytes"
    assert brief_response.status_code == 200
    assert brief_response.json()["audience"] == ""
    assert saved_brief.status_code == 200
    assert saved_brief.json()["platforms"] == ["TikTok"]
    assert phase_two_without_keep.status_code == 400
    assert kept.status_code == 202
    assert phase_two.status_code == 200
    assert phase_two.json()["editorial"]["selected_candidate_ids"] == ["clip-01"]
    assert shared_direction.status_code == 200
    assert shared_direction.json()["audience"] == "Shared audience"
    assert direction.status_code == 200
    assert saved_direction.status_code == 200
    assert saved_direction.json()["audience"] == "Estate-sale owners"
    assert saved_direction.json()["text_direction"] == "Highlight the result, not every word."
    assert direction_context.json()["is_override"] is True
    assert no_notes_response.status_code == 200
    assert no_notes_response.json()["notes"] == []
    assert no_notes_response.json()["versions"][0]["id"] == "clip-01-v1"
    assert created.status_code == 201
    assert disclosure.status_code == 200
    assert disclosure.json()["context_kind"] == "candidate"
    assert disclosure.json()["source_start"] == 10
    assert disclosure.json()["source_end"] == 50
    assert disclosure.json()["window_count"] == 1
    assert disclosure.json()["max_window_seconds"] == 120
    assert disclosure.json()["windows"] == [
        {
            "id": "context-window-0001-of-0001",
            "index": 1,
            "count": 1,
            "source_start": 10,
            "source_end": 50,
            "duration_seconds": 40,
        }
    ]
    assert history.status_code == 200
    assert history.json()["notes"][0]["text"] == "Open with the property reveal."
    assert updated.status_code == 200
    assert updated.json()["ready"] is False
    assert deleted.status_code == 204
    assert store.load(project_id).candidates[0].start == 10
