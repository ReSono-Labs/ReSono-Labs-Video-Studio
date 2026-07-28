from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from resono_clipper.editorial import (
    ContextSelection,
    EditorialError,
    EditorialLedgerService,
    context_windows,
    validate_context_windows,
)
from resono_clipper.models import (
    CandidateDecision,
    ClipCandidate,
    EditorialAction,
    EditorialAudioPolicy,
    EditorialCaptionPolicy,
    EditorialBrief,
    EditorialNoteCreate,
    EditorialNoteIntent,
    EditorialRevisionPlan,
    GeminiEditorialResponse,
    ProviderUsage,
    RevisionEvidence,
    RevisionEvidenceKind,
    RevisionEvidenceSupport,
    ScoreDimensions,
    TranscriptWord,
)
from resono_clipper.projects import ProjectStore, write_json_atomic
from resono_clipper.reframe import FramingPlan
from resono_clipper.revise import (
    EditorialPlanResult,
    EditorialContextWindowRequest,
    EditorialResolutionError,
    EditorialRevisionService,
    GeminiFileEditorialClient,
    _bounded_editorial_transcript_lines,
    editorial_response_schema,
    validate_editorial_response,
)
from resono_clipper.transcribe import transcript_path

from .conftest import project_state


def _candidate() -> ClipCandidate:
    return ClipCandidate(
        id="clip-01",
        coarse_start=10,
        coarse_end=50,
        start=10,
        end=50,
        title="A complete visual demonstration",
        reason="It contains a complete visual workflow.",
        scores=ScoreDimensions(
            hook=4,
            self_contained=5,
            value=4,
            ending=4,
            energy=3,
            visual_interest=5,
            request_fit=4,
            overall=4.1,
        ),
        decision=CandidateDecision.KEEP,
        preview_path="previews/clip-01.mp4",
    )


def _project_with_editorial(settings, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    source_bytes = b"original source bytes"
    (project_dir / "source.mp4").write_bytes(source_bytes)
    (project_dir / "previews" / "clip-01.mp4").write_bytes(b"existing preview")
    project = project_state(project_id)
    project.source.sha256 = hashlib.sha256(source_bytes).hexdigest()
    project.source.duration_seconds = 80
    project.candidates = [_candidate()]
    store.save(project)
    write_json_atomic(
        transcript_path(project_dir),
        {"schema_version": 1, "model": "none", "language": "none", "duration_seconds": 80, "segments": []},
    )
    ledger = EditorialLedgerService(store)
    ledger.initialize_candidate(project_id, "clip-01")
    ledger.create_note(
        project_id,
        "clip-01",
        EditorialNoteCreate(
            intent=EditorialNoteIntent.CAPTION_OR_OVERLAY,
            source_time=12,
            candidate_time=2,
            text="Use a short factual headline at the beginning.",
            ready=True,
        ),
        id_factory=lambda _length: "abc123def456",
    )
    return store, project_id, project_dir, ledger


def _plan(project_hash: str) -> GeminiEditorialResponse:
    return GeminiEditorialResponse(
        source_sha256=project_hash,
        candidate_id="clip-01",
        version_id="clip-01-v1",
        context_start=10,
        context_end=50,
        plan=EditorialRevisionPlan(
            action=EditorialAction.ADJUST_CONTIGUOUS_RANGE,
            source_start=12,
            source_end=42,
            decision_summary="Start at the first clear product action and add one factual label.",
            evidence=[
                RevisionEvidence(kind=RevisionEvidenceKind.VISUAL, start=12, end=15, supports=RevisionEvidenceSupport.BOUNDARY),
                RevisionEvidence(kind=RevisionEvidenceKind.VISUAL, start=12, end=15, supports=RevisionEvidenceSupport.OVERLAY),
            ],
            overlay={"text": "Catalog one item from a photo", "start": 0, "end": 3, "evidence_index": 1},
            caption_policy=EditorialCaptionPolicy.NONE,
            audio_policy=EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
        ),
    )


def test_editorial_resolution_uses_only_context_and_preserves_version_history(settings, monkeypatch) -> None:
    store, project_id, project_dir, ledger = _project_with_editorial(settings, monkeypatch)
    captured: dict[str, object] = {}

    class FakeClient:
        def analyze(
            self,
            proxy_path: Path,
            prompt: str,
            response_schema: dict[str, object],
        ) -> EditorialPlanResult:
            captured["proxy"] = proxy_path
            captured["prompt"] = prompt
            captured["response_schema"] = response_schema
            return EditorialPlanResult(
                response=_plan(store.load(project_id).source.sha256),
                usage=ProviderUsage(input_tokens=123, output_tokens=45, total_tokens=168),
            )

    class FakeRenderer:
        def render(self, _source, candidate, _framing, _subtitles, output, _log, has_audio=True, audio_policy=None):
            captured["rendered_candidate"] = candidate
            captured["has_audio"] = has_audio
            captured["audio_policy"] = audio_policy
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"new local preview")

    class FakeFullRenderer:
        def render(self, _source, candidate, _framing, _subtitles, output, _log, has_audio=True, audio_policy=None):
            captured["full_candidate"] = candidate
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"final local video")

    def proxy_runner(command, *_args, **_kwargs):
        Path(command[-1]).write_bytes(b"bounded proxy")
        return SimpleNamespace()

    service = EditorialRevisionService(
        store,
        settings,
        ledger_service=ledger,
        client_factory=lambda _key, _model: FakeClient(),
        runner=proxy_runner,
        framing_analyzer=lambda _source, _candidate, source: FramingPlan(
            mode="fit_blur", source_width=source.width, source_height=source.height
        ),
        renderer=FakeRenderer(),
        full_renderer=FakeFullRenderer(),
    )

    disclosure = service.disclosure(project_id, "clip-01")
    started, should_run = service.begin(project_id, "clip-01")
    completed = service.run_started(project_id, "clip-01")
    history = ledger.load_history(project_id, "clip-01")

    assert disclosure.context_kind == "candidate"
    assert (disclosure.source_start, disclosure.source_end) == (10, 50)
    assert should_run is True
    assert started.active_stage.value == "editorial_resolution"
    assert completed.error is None
    assert history is not None
    assert [version.id for version in history.versions] == ["clip-01-v1", "clip-01-v2"]
    version = history.versions[-1]
    assert version.artifacts.preview_path == "editorial/previews/clip-01-v2.mp4"
    assert version.artifacts.context_proxy_path == "editorial/proxies/clip-01-v1-context.mp4"
    assert (project_dir / version.artifacts.preview_path).read_bytes() == b"new local preview"
    assert (project_dir / version.artifacts.context_proxy_path).read_bytes() == b"bounded proxy"
    assert version.usage is not None and version.usage.total_tokens == 168
    assert "Use a short factual headline" in captured["prompt"]
    assert captured["response_schema"]["properties"]["version_id"]["enum"] == ["clip-01-v1"]
    assert captured["rendered_candidate"].start == 12
    assert captured["audio_policy"] is EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO
    assert store.load(project_id).candidates[0].start == 10

    export_started, export_should_run = service.begin_final_export(project_id, "clip-01", "clip-01-v2")
    exported = service.run_final_export(project_id, "clip-01", "clip-01-v2")
    exported_history = ledger.load_history(project_id, "clip-01")

    assert export_should_run is True
    assert export_started.active_stage.value == "export"
    assert exported.error is None
    assert exported_history is not None
    assert exported_history.versions[-1].artifacts.output_path == "outputs/clip-01-v2.mp4"
    assert (settings.output_dir / project_id / "clip-01-v2.mp4").read_bytes() == b"final local video"
    assert captured["full_candidate"].end == 42


def test_editorial_resolution_rejects_out_of_context_plan_without_new_version(settings, monkeypatch) -> None:
    store, project_id, _project_dir, ledger = _project_with_editorial(settings, monkeypatch)

    class UnsafeClient:
        def analyze(
            self,
            _proxy_path: Path,
            _prompt: str,
            _response_schema: dict[str, object],
        ) -> EditorialPlanResult:
            response = _plan(store.load(project_id).source.sha256)
            return EditorialPlanResult(response=response.model_copy(update={"context_end": 51}))

    def proxy_runner(command, *_args, **_kwargs):
        Path(command[-1]).write_bytes(b"bounded proxy")
        return SimpleNamespace()

    service = EditorialRevisionService(
        store,
        settings,
        ledger_service=ledger,
        client_factory=lambda _key, _model: UnsafeClient(),
        runner=proxy_runner,
    )

    service.begin(project_id, "clip-01")
    completed = service.run_started(project_id, "clip-01")
    history = ledger.load_history(project_id, "clip-01")

    assert completed.error is not None and "different video context" in completed.error
    assert history is not None and len(history.versions) == 1


@pytest.mark.parametrize("duration", [5.0, 65.0, 130.0])
def test_editorial_revision_duration_is_source_contained_not_globally_capped(
    settings,
    monkeypatch,
    duration: float,
) -> None:
    store, project_id, _project_dir, ledger = _project_with_editorial(settings, monkeypatch)
    project = store.load(project_id)
    project.source.duration_seconds = 180
    store.save(project)
    history = ledger.load_history(project_id, "clip-01")
    assert history is not None
    version = history.versions[-1]
    end = 10 + duration
    context = ContextSelection(kind="source_context", source_start=10, source_end=end)
    response = GeminiEditorialResponse(
        source_sha256=project.source.sha256,
        candidate_id="clip-01",
        version_id=version.id,
        context_start=10,
        context_end=end,
        plan=EditorialRevisionPlan(
            action=EditorialAction.ADJUST_CONTIGUOUS_RANGE,
            source_start=10,
            source_end=end,
            decision_summary="Keep the complete source-supported sequence.",
            evidence=[
                RevisionEvidence(
                    kind=RevisionEvidenceKind.VISUAL,
                    start=10,
                    end=min(end, 11),
                    supports=RevisionEvidenceSupport.BOUNDARY,
                )
            ],
            caption_policy=EditorialCaptionPolicy.NONE,
            audio_policy=EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
        ),
    )

    plan = validate_editorial_response(
        project,
        version,
        history.notes,
        context,
        EditorialBrief(),
        [],
        response,
    )

    assert plan.source_start == 10
    assert plan.source_end == end


def test_editorial_disclosure_uses_a_small_original_context_for_an_earlier_start(settings, monkeypatch) -> None:
    store, project_id, _project_dir, ledger = _project_with_editorial(settings, monkeypatch)
    ledger.create_note(
        project_id,
        "clip-01",
        EditorialNoteCreate(
            intent=EditorialNoteIntent.START_EARLIER,
            source_time=6,
            candidate_time=None,
            text="Show the preceding screen first.",
            ready=True,
        ),
        id_factory=lambda _length: "fedcba654321",
    )
    service = EditorialRevisionService(store, settings, ledger_service=ledger)

    disclosure = service.disclosure(project_id, "clip-01")

    assert disclosure.context_kind == "source_context"
    assert (disclosure.source_start, disclosure.source_end) == (1, 55)
    assert [(window.source_start, window.source_end) for window in disclosure.windows] == [(1, 55)]


def test_long_editorial_context_windows_cover_the_complete_interval_and_reject_drift() -> None:
    context = ContextSelection(kind="source_context", source_start=10, source_end=260)
    windows = list(context_windows(context))

    assert [(window.source_start, window.source_end) for window in windows] == [
        (10, 130),
        (125, 245),
        (240, 260),
    ]
    assert all(window.duration_seconds <= 120 for window in windows)
    validate_context_windows(context, windows)

    invalid_sets = [
        windows[:-1],
        [windows[0], windows[0], windows[2]],
        [windows[1], windows[0], windows[2]],
        [windows[0], replace(windows[1], source_end=244), windows[2]],
    ]
    for invalid in invalid_sets:
        with pytest.raises(EditorialError, match="windows"):
            validate_context_windows(context, invalid)


def test_editorial_transcript_window_is_bounded_and_spans_its_complete_interval() -> None:
    words = [
        TranscriptWord(text=f"word-{index}", start=index * 0.25, end=index * 0.25 + 0.2)
        for index in range(1_000)
    ]

    lines, compacted = _bounded_editorial_transcript_lines(words)

    assert compacted is True
    assert len(lines) <= 400
    assert "word-0" in lines[0]
    assert "word-999" in lines[-1]


def test_editorial_service_routes_long_context_through_independent_window_requests(settings, monkeypatch) -> None:
    store, project_id, _project_dir, ledger = _project_with_editorial(settings, monkeypatch)
    project = store.load(project_id)
    project.source.duration_seconds = 180
    store.save(project)
    saved_ledger = ledger.load_ledger(project_id)
    saved_ledger.histories[0].versions[-1].source_end = 150
    ledger.save_ledger(project_id, saved_ledger)
    captured: dict[str, object] = {}

    class WindowedClient:
        def analyze(
            self,
            _proxy_path: Path,
            _prompt: str,
            _response_schema: dict[str, object],
        ) -> EditorialPlanResult:
            raise AssertionError("A long context was sent through the single-window client method.")

        def analyze_windowed(
            self,
            requests: list[EditorialContextWindowRequest],
            prompt: str,
            response_schema: dict[str, object],
        ) -> EditorialPlanResult:
            captured["requests"] = requests
            captured["prompt"] = prompt
            captured["response_schema"] = response_schema
            return EditorialPlanResult(
                response=GeminiEditorialResponse(
                    source_sha256=project.source.sha256,
                    candidate_id="clip-01",
                    version_id="clip-01-v1",
                    context_start=10,
                    context_end=150,
                    plan=EditorialRevisionPlan(
                        action=EditorialAction.APPROVE_AS_IS,
                        source_start=10,
                        source_end=150,
                        decision_summary="The complete source-supported sequence already satisfies the saved request.",
                        evidence=[
                            RevisionEvidence(
                                kind=RevisionEvidenceKind.VISUAL,
                                start=10,
                                end=11,
                                supports=RevisionEvidenceSupport.BOUNDARY,
                            )
                        ],
                        caption_policy=EditorialCaptionPolicy.NONE,
                        audio_policy=EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO,
                    ),
                )
            )

    def proxy_runner(command, *_args, **_kwargs):
        Path(command[-1]).write_bytes(b"bounded proxy")
        return SimpleNamespace()

    service = EditorialRevisionService(
        store,
        settings,
        ledger_service=ledger,
        client_factory=lambda _key, _model: WindowedClient(),
        runner=proxy_runner,
    )

    service.begin(project_id, "clip-01")
    completed = service.run_started(project_id, "clip-01")
    history = ledger.load_history(project_id, "clip-01")

    assert completed.error is None
    requests = captured["requests"]
    assert [(request.window.source_start, request.window.source_end) for request in requests] == [
        (10, 130),
        (125, 150),
    ]
    assert all(request.window.duration_seconds <= 120 for request in requests)
    assert captured["response_schema"]["properties"]["context_end"]["enum"] == [150]
    assert history is not None
    assert history.versions[-1].artifacts.context_proxy_paths == [
        "editorial/proxies/clip-01-v1-context-window-0001-of-0002.mp4",
        "editorial/proxies/clip-01-v1-context-window-0002-of-0002.mp4",
    ]


def test_gemini_editorial_client_uploads_all_ordered_context_windows_and_deletes_each(tmp_path: Path) -> None:
    proxies = [tmp_path / "window-1.mp4", tmp_path / "window-2.mp4"]
    for proxy in proxies:
        proxy.write_bytes(b"proxy")
    uploaded: list[Path] = []
    deleted: list[str] = []
    calls: list[dict[str, object]] = []
    response = _plan("a" * 64)
    windows = context_windows(ContextSelection(kind="source_context", source_start=10, source_end=140))
    requests = [
        EditorialContextWindowRequest(
            window=window,
            proxy_path=proxy,
            source_sha256="a" * 64,
            version_id="clip-01-v1",
        )
        for window, proxy in zip(windows, proxies, strict=True)
    ]

    class Files:
        def upload(self, *, file: Path):
            uploaded.append(file)
            index = len(uploaded)
            return SimpleNamespace(
                name=f"files/editorial-{index}",
                uri=f"gemini://editorial-{index}",
                mime_type="video/mp4",
                state="ACTIVE",
            )

        def delete(self, *, name: str):
            deleted.append(name)

    class Interactions:
        def create(self, **options):
            calls.append(options)
            if len(calls) <= len(windows):
                window = windows[len(calls) - 1]
                payload = {
                    "schema_version": 1,
                    "source_sha256": "a" * 64,
                    "version_id": "clip-01-v1",
                    "window_id": window.id,
                    "window_index": window.index,
                    "window_count": window.count,
                    "visible_sequence_summary": f"Visible evidence for {window.id}.",
                    "evidence": [
                        {
                            "source_start": window.source_start,
                            "source_end": min(window.source_end, window.source_start + 1),
                            "visible_evidence": "The requested source action is visible.",
                        }
                    ],
                }
                return SimpleNamespace(output_text=json.dumps(payload), usage_metadata=None)
            return SimpleNamespace(output_text=response.model_dump_json(), usage_metadata=None)

    client = GeminiFileEditorialClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    final_schema = GeminiEditorialResponse.model_json_schema()
    result = client.analyze_windowed(requests, "complete ordered context", final_schema)

    assert result.response == response
    assert uploaded == proxies
    assert deleted == ["files/editorial-1", "files/editorial-2"]
    assert [[part["type"] for part in call["input"]] for call in calls] == [
        ["video", "text"],
        ["video", "text"],
        ["text"],
    ]
    assert [calls[0]["input"][0]["uri"], calls[1]["input"][0]["uri"]] == [
        "gemini://editorial-1",
        "gemini://editorial-2",
    ]
    assert "context-window-0002-of-0002" in calls[-1]["input"][0]["text"]
    first_window_schema = calls[0]["response_format"]["schema"]
    assert first_window_schema["properties"]["source_sha256"]["enum"] == ["a" * 64]
    assert first_window_schema["properties"]["version_id"]["enum"] == ["clip-01-v1"]
    assert first_window_schema["properties"]["window_id"]["enum"] == [windows[0].id]


def test_windowed_editorial_client_rejects_hash_mismatch_and_deletes_remote_file(tmp_path: Path) -> None:
    proxy = tmp_path / "window.mp4"
    proxy.write_bytes(b"proxy")
    window = context_windows(ContextSelection(kind="source_context", source_start=10, source_end=130))[0]
    request = EditorialContextWindowRequest(
        window=window,
        proxy_path=proxy,
        source_sha256="a" * 64,
        version_id="clip-01-v1",
    )
    deleted: list[str] = []

    class Files:
        def upload(self, *, file: Path):
            assert file == proxy
            return SimpleNamespace(
                name="files/editorial-window",
                uri="gemini://editorial-window",
                mime_type="video/mp4",
                state="ACTIVE",
            )

        def delete(self, *, name: str):
            deleted.append(name)

    class Interactions:
        def create(self, **_options):
            payload = {
                "schema_version": 1,
                "source_sha256": "b" * 64,
                "version_id": "clip-01-v1",
                "window_id": window.id,
                "window_index": window.index,
                "window_count": window.count,
                "visible_sequence_summary": "Visible source evidence.",
                "evidence": [],
            }
            return SimpleNamespace(output_text=json.dumps(payload), usage_metadata=None)

    client = GeminiFileEditorialClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    with pytest.raises(EditorialResolutionError, match="does not match"):
        client.analyze_windowed(
            [request],
            "complete context",
            GeminiEditorialResponse.model_json_schema(),
        )
    assert deleted == ["files/editorial-window"]


def test_gemini_editorial_client_deletes_remote_file_after_failure(tmp_path: Path) -> None:
    proxy = tmp_path / "bounded.mp4"
    proxy.write_bytes(b"proxy")
    deleted: list[str] = []

    class Files:
        def upload(self, *, file: Path):
            assert file == proxy
            return SimpleNamespace(name="files/editorial", uri="gemini://editorial", mime_type="video/mp4", state="ACTIVE")

        def delete(self, *, name: str):
            deleted.append(name)

    class Interactions:
        def create(self, **_kwargs):
            raise RuntimeError("network failure")

    client = GeminiFileEditorialClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    with pytest.raises(EditorialResolutionError, match="could not review"):
        client.analyze(proxy, "prompt", GeminiEditorialResponse.model_json_schema())
    assert deleted == ["files/editorial"]


def test_editorial_response_schema_binds_every_local_identity(settings, monkeypatch) -> None:
    store, project_id, _project_dir, ledger = _project_with_editorial(settings, monkeypatch)
    project = store.load(project_id)
    history = ledger.load_history(project_id, "clip-01")
    assert history is not None
    version = history.versions[-1]
    context = ContextSelection(kind="candidate", source_start=10, source_end=50)

    schema = editorial_response_schema(project, version, context)
    properties = schema["properties"]

    assert properties["source_sha256"]["enum"] == [project.source.sha256]
    assert properties["candidate_id"]["enum"] == ["clip-01"]
    assert properties["version_id"]["enum"] == ["clip-01-v1"]
    assert properties["context_start"]["enum"] == [10]
    assert properties["context_end"]["enum"] == [50]
