from __future__ import annotations

from types import SimpleNamespace

from resono_clipper.interview import (
    GeminiInterviewClient,
    InterviewReply,
    InterviewService,
    _parse_interview_reply,
    _public_urls,
)
from resono_clipper.models import (
    InterviewMessage,
    InterviewModeInput,
    InterviewPlanUpdate,
    PlanningCitation,
    PresentationMode,
    StrategyBrief,
    VideoOutcomeType,
    InterviewRole,
)
from resono_clipper.projects import ProjectStore

from .conftest import project_state


def test_interview_is_local_stateless_and_synchronizes_strategy(settings, monkeypatch) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    project = project_state(project_id)
    project.request.description = "Help explain our catalog workflow."
    store.save(project)
    prompts: list[str] = []

    class FakeClient:
        def respond(
            self,
            prompt: str,
            *,
            use_url_context: bool,
            use_google_search: bool,
        ) -> InterviewReply:
            prompts.append(prompt)
            assert use_url_context is False
            assert use_google_search is False
            return InterviewReply(
                "I recommend a practical product demonstration.",
                InterviewPlanUpdate(
                    ready=True,
                    brief=StrategyBrief(
                        outcome_type=VideoOutcomeType.DEMONSTRATE,
                        audience="Estate-sale business owners",
                        destinations=["LinkedIn", "YouTube Shorts"],
                        viewer_outcome="Understand how fast cataloging can be.",
                        recommended_structure=["show the manual problem", "demonstrate the workflow", "show the result"],
                        duration_guidance="Use the shortest complete demonstration.",
                    ),
                ),
            )

    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    service = InterviewService(store, "test-model", client_factory=lambda _key, _model: FakeClient())

    initial = service.load(project_id)
    completed = service.respond(project_id, "I don't know which format is best.")
    reloaded = service.load(project_id)

    assert initial.mode is PresentationMode.ASSISTED
    assert completed.ready is True
    assert reloaded == completed
    assert len(reloaded.messages) == 3
    assert "I don't know" in prompts[0]
    assert "ALREADY uploaded" in prompts[0]
    assert project.source.original_name in prompts[0]
    assert "Do not ask whether footage" in prompts[0]
    assert "demonstrate" in store.load(project_id).request.strategy_summary.lower()
    saved = (project_dir / "editorial" / "interview.json").read_text(encoding="utf-8")
    assert "interaction_id" not in saved
    assert "test-only" not in saved


def test_advanced_mode_requires_explicit_local_choice(settings) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    service = InterviewService(store, "test-model")

    initial = service.load(project_id)
    advanced = service.set_mode(
        project_id,
        InterviewModeInput(mode=PresentationMode.ADVANCED),
    )

    assert initial.mode is PresentationMode.ASSISTED
    assert advanced.mode is PresentationMode.ADVANCED
    assert service.load(project_id).mode is PresentationMode.ADVANCED


def test_malformed_optional_bookkeeping_does_not_fail_the_conversation() -> None:
    reply = _parse_interview_reply(
        "That makes sense. Who is the primary audience?\n"
        '<planning_update>{"ready":"not-a-boolean","brief":{}}</planning_update>'
    )

    assert reply.message == "That makes sense. Who is the primary audience?"
    assert reply.update is None


def test_natural_reply_without_bookkeeping_still_reaches_downstream_context(settings, monkeypatch) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))

    class NaturalClient:
        def respond(
            self,
            _prompt: str,
            *,
            use_url_context: bool,
            use_google_search: bool,
        ) -> InterviewReply:
            assert use_url_context is False
            assert use_google_search is False
            return InterviewReply("Use this as a calm website walkthrough.", update=None)

    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    service = InterviewService(store, "test-model", client_factory=lambda _key, _model: NaturalClient())
    completed = service.respond(project_id, "I want customers to understand the workflow.")

    assert completed.messages[-1].text == "Use this as a calm website walkthrough."
    downstream = store.load(project_id).request.strategy_summary
    assert "I want customers to understand the workflow." in downstream
    assert "Use this as a calm website walkthrough." in downstream


def test_retry_after_provider_failure_does_not_duplicate_the_user_message(settings, monkeypatch) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))

    class NaturalClient:
        def respond(
            self,
            _prompt: str,
            *,
            use_url_context: bool,
            use_google_search: bool,
        ) -> InterviewReply:
            return InterviewReply("Estate-sale planners are the likely primary audience.")

    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    service = InterviewService(store, "test-model", client_factory=lambda _key, _model: NaturalClient())
    document = service.load(project_id)
    document.messages.append(InterviewMessage(role=InterviewRole.USER, text="I don't know."))
    service._save(project_id, document)

    completed = service.respond(project_id, "I don't know.")

    assert [message.text for message in completed.messages].count("I don't know.") == 1


def test_missing_optional_update_uses_strict_extraction_fallback(settings, monkeypatch) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    extraction_prompts: list[str] = []

    class NaturalClient:
        def respond(
            self,
            _prompt: str,
            *,
            use_url_context: bool,
            use_google_search: bool,
        ) -> InterviewReply:
            return InterviewReply("Estate-sale planners are the likely audience.", update=None)

        def extract(self, prompt: str) -> InterviewPlanUpdate:
            extraction_prompts.append(prompt)
            return InterviewPlanUpdate(
                ready=True,
                brief=StrategyBrief(
                    outcome_type=VideoOutcomeType.DEMONSTRATE,
                    audience="Estate-sale planners",
                    destinations=["Website"],
                    viewer_outcome="Understand the catalog workflow.",
                    recommended_structure=["show the problem", "demonstrate the workflow", "show the result"],
                ),
            )

    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    service = InterviewService(store, "test-model", client_factory=lambda _key, _model: NaturalClient())
    completed = service.respond(project_id, "The audience is estate-sale planners.")

    assert completed.brief.audience == "Estate-sale planners"
    assert completed.ready is True
    assert completed.plan_updated_at is not None
    assert completed.plan_update_note == "Current plan updated from this conversation."
    assert extraction_prompts


def test_gemini_interview_enables_requested_research_and_extracts_citations() -> None:
    calls: list[dict[str, object]] = []

    class Interactions:
        def create(self, **options):
            calls.append(options)
            return SimpleNamespace(
                output_text="I reviewed the site and recommend a product demonstration.",
                steps=[
                    {"type": "google_search_call", "arguments": {"queries": ["estate sale software workflow"]}},
                    {
                        "type": "model_output",
                        "content": [
                            {
                                "annotations": [
                                    {
                                        "type": "url_citation",
                                        "title": "ReSono Estate Sale",
                                        "url": "https://estatesale.resonolabs.com/",
                                    }
                                ]
                            }
                        ],
                    },
                ],
            )

    factory = lambda **_kwargs: SimpleNamespace(interactions=Interactions())
    client = GeminiInterviewClient("test-only", "test-model", client_factory=factory)
    reply = client.respond(
        "Inspect https://estatesale.resonolabs.com and search current guidance.",
        use_url_context=True,
        use_google_search=True,
    )

    assert calls[0]["tools"] == [{"type": "url_context"}, {"type": "google_search"}]
    assert reply.tools == ("url_context", "google_search")
    assert reply.research_queries == ("estate sale software workflow",)
    assert reply.citations == (
        PlanningCitation(
            title="ReSono Estate Sale",
            url="https://estatesale.resonolabs.com/",
        ),
    )


def test_public_url_detection_normalizes_bare_domains_and_rejects_local_targets() -> None:
    assert _public_urls("Please inspect estatesale.resonolabs.com.") == (
        "https://estatesale.resonolabs.com",
    )
    assert _public_urls("Inspect http://localhost:8765 and http://127.0.0.1.") == ()
