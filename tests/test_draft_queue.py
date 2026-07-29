from __future__ import annotations

import time
from threading import Event

from fastapi.testclient import TestClient

from resono_clipper.app import create_app
from resono_clipper.editorial import EditorialLedgerService
from resono_clipper.models import (
    CandidateDecision,
    ClipCandidate,
    CreativeDirectionInput,
    DraftQueue,
    DraftQueueItem,
    DraftQueueItemStatus,
    ProjectStatus,
    ScoreDimensions,
)
from resono_clipper.projects import ProjectStore

from .conftest import project_state


def _candidate(candidate_id: str, start: float) -> ClipCandidate:
    return ClipCandidate(
        id=candidate_id,
        coarse_start=start,
        coarse_end=start + 40,
        start=start,
        end=start + 40,
        title=f"Candidate {candidate_id}",
        reason="One complete source-supported idea.",
        scores=ScoreDimensions(
            hook=4,
            self_contained=4,
            value=4,
            ending=4,
            energy=4,
            visual_interest=4,
            request_fit=4,
            overall=4,
        ),
        decision=CandidateDecision.KEEP,
        preview_path=f"previews/{candidate_id}.mp4",
    )


def test_draft_batch_is_durable_sequential_and_isolates_one_clip_failure(settings) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.source.duration_seconds = 120
    project.candidates = [_candidate("clip-01", 5), _candidate("clip-02", 55)]
    store.save(project)
    ledger = EditorialLedgerService(store)
    ledger.initialize_candidate(project_id, "clip-01")
    ledger.initialize_candidate(project_id, "clip-02")
    ledger.save_shared_creative_direction(
        project_id,
        CreativeDirectionInput(audience="Busy operators", narration_direction="Be concise."),
    )
    calls: list[str] = []

    class FakeNarrationService:
        def begin(self, batch_project_id, candidate_id, _request):
            calls.append(candidate_id)
            return store.load(batch_project_id), True

        def run_started(self, batch_project_id, candidate_id, _request):
            current = store.load(batch_project_id)
            if candidate_id == "clip-02":
                current.last_error_candidate_id = candidate_id
                current.error = "Gemini quota is currently exhausted for this API key."
            else:
                current.error = None
            current.status = ProjectStatus.REVIEW
            store.save(current)
            return current

    app = create_app(
        settings=settings,
        store=store,
        editorial_service=ledger,
        narration_service=FakeNarrationService(),
        startup_validator=lambda _settings: None,
    )

    with TestClient(app) as client:
        started = client.post(
            f"/api/projects/{project_id}/editorial/drafts",
            json={
                "candidate_ids": ["clip-01", "clip-02"],
                "voice": "Kore",
                "delivery_style": "clear_confident",
            },
        )
        assert started.status_code == 202
        for _ in range(100):
            current = client.get(f"/api/projects/{project_id}").json()
            if current["active_operation"] is None:
                break
            time.sleep(0.01)

    assert calls == ["clip-01", "clip-02"]
    assert current["active_operation"] is None
    assert [item["status"] for item in current["draft_queue"]["items"]] == ["draft_ready", "failed"]
    assert current["draft_queue"]["items"][1]["error"].startswith("Gemini quota")


def test_failed_draft_resolves_from_review_with_saved_direction(settings) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.source.duration_seconds = 60
    project.candidates = [_candidate("clip-01", 5)]
    store.save(project)
    ledger = EditorialLedgerService(store)
    ledger.initialize_candidate(project_id, "clip-01")
    ledger.save_shared_creative_direction(
        project_id,
        CreativeDirectionInput(audience="Families", narration_direction="Explain the visible workflow."),
    )
    project = store.load(project_id)
    project.draft_queue = DraftQueue(
        id="123456abcdef",
        items=[
            DraftQueueItem(
                candidate_id="clip-01",
                status=DraftQueueItemStatus.FAILED,
                error="The saved plan failed a local gate.",
            )
        ],
    )
    project.status = ProjectStatus.REVIEW
    store.save(project)
    captured: dict[str, object] = {}
    entered = Event()
    release = Event()

    class FakeNarrationService:
        def begin(self, request_project_id, candidate_id, request):
            captured["candidate_id"] = candidate_id
            captured["request"] = request
            current = store.load(request_project_id)
            current.status = ProjectStatus.RENDERING
            store.save(current)
            return current, True

        def run_started(
            self,
            request_project_id,
            candidate_id,
            request,
            *,
            resolve_failed_plan=False,
            progress=None,
        ):
            captured["resolve_failed_plan"] = resolve_failed_plan
            assert progress is not None
            progress("Resolving the exact failure with Gemini")
            captured["milestone"] = store.load(request_project_id).active_operation.milestone
            entered.set()
            release.wait(timeout=2)
            current = store.load(request_project_id)
            current.status = ProjectStatus.REVIEW
            current.last_error_candidate_id = None
            current.error = None
            store.save(current)
            return current

    app = create_app(
        settings=settings,
        store=store,
        editorial_service=ledger,
        narration_service=FakeNarrationService(),
        startup_validator=lambda _settings: None,
    )

    with TestClient(app) as client:
        try:
            started = client.post(
                f"/api/projects/{project_id}/candidates/clip-01/editorial/narration/resolve-failure"
            )
            assert started.status_code == 202
            assert entered.wait(timeout=1)
            working = client.get(f"/api/projects/{project_id}").json()
            assert working["active_operation"]["milestone"] == "Resolving the exact failure with Gemini"
            assert working["active_operation"]["candidate_id"] == "clip-01"
        finally:
            release.set()
        for _ in range(100):
            current = client.get(f"/api/projects/{project_id}").json()
            if current["draft_queue"]["items"][0]["status"] == "draft_ready":
                break
            time.sleep(0.01)

    assert captured["candidate_id"] == "clip-01"
    assert captured["resolve_failed_plan"] is True
    assert captured["milestone"] == "Resolving the exact failure with Gemini"
    assert captured["request"].audience == "Families"
    assert captured["request"].extra_direction == "Explain the visible workflow."
    assert current["draft_queue"]["items"][0] == {
        "candidate_id": "clip-01",
        "status": "draft_ready",
        "error": None,
    }
    assert current["active_operation"] is None
