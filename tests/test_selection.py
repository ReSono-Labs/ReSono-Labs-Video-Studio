from __future__ import annotations

import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from resono_clipper.models import (
    GeminiCandidate,
    GeminiScoreDimensions,
    GeminiSelectionResponse,
    ProjectStatus,
    Stage,
    TranscriptDocument,
    TranscriptSegment,
    TranscriptWord,
)
from resono_clipper.projects import ProjectStore, write_json_atomic
from resono_clipper.select import (
    GeminiAnalysisResult,
    GeminiFileSelectionClient,
    GeminiSelectionError,
    SelectionError,
    SelectionService,
    analysis_path,
    analysis_proxy_path,
    build_selection_prompt,
    correct_candidates,
    create_analysis_proxy,
)
from resono_clipper.transcribe import transcript_path

from .conftest import project_state


def _scores(value: int = 4) -> GeminiScoreDimensions:
    return GeminiScoreDimensions(
        hook=value,
        self_contained=value,
        value=value,
        ending=value,
        energy=value,
        visual_interest=value,
        request_fit=value,
    )


def _candidate(start: float = 11.2, end: float = 33.1, score: int = 4) -> GeminiCandidate:
    return GeminiCandidate(
        coarse_start=start,
        coarse_end=end,
        title="A complete explanation",
        reason="It starts with a useful point and reaches a clear finish.",
        scores=_scores(score),
    )


def _transcript() -> TranscriptDocument:
    words = [
        TranscriptWord(text=" Earlier.", start=0.0, end=1.0),
        TranscriptWord(text=" This", start=10.0, end=11.0),
        TranscriptWord(text=" is", start=11.0, end=12.0),
        TranscriptWord(text=" one", start=12.0, end=13.0),
        TranscriptWord(text=" useful", start=13.0, end=14.0),
        TranscriptWord(text=" explanation", start=14.0, end=15.0),
        TranscriptWord(text=" with", start=15.0, end=16.0),
        TranscriptWord(text=" a", start=16.0, end=17.0),
        TranscriptWord(text=" natural", start=17.0, end=18.0),
        TranscriptWord(text=" middle", start=18.0, end=19.0),
        TranscriptWord(text=" and", start=19.0, end=20.0),
        TranscriptWord(text=" a", start=20.0, end=21.0),
        TranscriptWord(text=" complete", start=21.0, end=22.0),
        TranscriptWord(text=" thought", start=22.0, end=23.0),
        TranscriptWord(text=" that", start=23.0, end=24.0),
        TranscriptWord(text=" stays", start=24.0, end=25.0),
        TranscriptWord(text=" focused", start=25.0, end=26.0),
        TranscriptWord(text=" until", start=26.0, end=27.0),
        TranscriptWord(text=" the", start=27.0, end=28.0),
        TranscriptWord(text=" final", start=28.0, end=29.0),
        TranscriptWord(text=" natural", start=29.0, end=30.0),
        TranscriptWord(text=" then", start=30.0, end=31.0),
        TranscriptWord(text=" reaches", start=31.0, end=32.0),
        TranscriptWord(text=" its", start=32.0, end=33.0),
        TranscriptWord(text=" finish.", start=33.0, end=34.0),
        TranscriptWord(text=" Later.", start=70.0, end=71.0),
    ]
    return TranscriptDocument(
        model="small.en",
        language="en",
        duration_seconds=80.0,
        segments=[TranscriptSegment(start=0.0, end=71.0, text="Transcript fixture.", words=words)],
    )


def _response(*candidates: GeminiCandidate) -> GeminiSelectionResponse:
    return GeminiSelectionResponse(candidates=list(candidates), insufficient_reason=None)


def _visual_only_transcript() -> TranscriptDocument:
    return TranscriptDocument(model="none", language="none", duration_seconds=80.0, segments=[])


def test_selection_schema_rejects_unsafe_extra_fields_and_empty_reason() -> None:
    payload = _response(_candidate()).model_dump(mode="json")
    payload["candidates"][0]["unexpected"] = "unsafe"
    with pytest.raises(ValidationError):
        GeminiSelectionResponse.model_validate(payload)

    with pytest.raises(ValidationError, match="requires insufficient_reason"):
        GeminiSelectionResponse(candidates=[], insufficient_reason=None)


def test_local_boundary_correction_prefers_real_sentence_edges_and_computes_score() -> None:
    corrected = correct_candidates(_response(_candidate()), _transcript(), 80.0)

    assert corrected.insufficient_reason is None
    assert len(corrected.candidates) == 1
    candidate = corrected.candidates[0]
    assert candidate.start == 10.0
    assert candidate.end == 34.0
    assert candidate.transcript.startswith("This is one useful")
    assert candidate.scores.overall == 4.0
    assert candidate.framing_mode is None


def test_local_correction_accepts_complete_long_candidate_and_deduplicates_overlaps() -> None:
    long_candidate = _candidate(start=0.0, end=71.0, score=5)
    accepted = correct_candidates(_response(long_candidate), _transcript(), 80.0)
    assert len(accepted.candidates) == 1
    assert accepted.candidates[0].start == 0.0
    assert accepted.candidates[0].end == 71.0

    lower_scored_duplicate = _candidate(score=3)
    deduplicated = correct_candidates(_response(_candidate(score=5), lower_scored_duplicate), _transcript(), 80.0)
    assert len(deduplicated.candidates) == 1
    assert deduplicated.candidates[0].scores.overall == 5.0


@pytest.mark.parametrize("duration", [5.0, 19.0, 65.0, 130.0, 1_800.0])
def test_visual_candidate_duration_is_source_contained_not_globally_capped(duration: float) -> None:
    transcript = TranscriptDocument(
        model="visual-only",
        language="und",
        duration_seconds=duration,
        segments=[],
    )
    result = correct_candidates(
        _response(_candidate(start=0.0, end=duration)),
        transcript,
        duration,
    )

    assert len(result.candidates) == 1
    assert result.candidates[0].start == 0.0
    assert result.candidates[0].end == duration


def test_nonfinite_visual_candidate_is_rejected_instead_of_clamped() -> None:
    candidate = _candidate(start=0.0, end=float("inf"))
    result = correct_candidates(
        _response(candidate),
        _visual_only_transcript(),
        80.0,
    )

    assert result.candidates == []
    assert result.insufficient_reason is not None


def test_selection_prompt_contains_current_request_and_timestamped_words() -> None:
    prompt = build_selection_prompt(_transcript(), "Find product explanations for founders.")

    assert "Find product explanations for founders." in prompt
    assert "[10.00-11.00] This" in prompt
    assert "Use the actual uploaded video for visual and audio context" in prompt
    assert "overall score" in prompt


def test_selection_prompt_blank_request_is_destination_agnostic() -> None:
    prompt = build_selection_prompt(_transcript(), "")

    assert "Find the strongest self-contained moments for a clear, useful short video." in prompt
    assert "social clips" not in prompt.lower()


def test_saved_no_cut_plan_requires_one_user_directed_continuous_candidate() -> None:
    strategy = """
Constraints: Keep as a single continuous video (do not slice into 40-second clips); Light trimming at start and end only if necessary
Duration guidance: Full length (~60–65 seconds) continuous video

Saved planning conversation:
user: I want one informative video.
""".strip()
    transcript = TranscriptDocument(
        model="visual-only",
        language="und",
        duration_seconds=65.278345,
        segments=[],
    )
    prompt = build_selection_prompt(
        transcript,
        "Use this on social media and my website.",
        strategy,
    )

    assert "HARD USER CONSTRAINT" in prompt
    assert "exactly one continuous candidate" in prompt
    assert "Do not target a preset duration" in prompt
    accepted = correct_candidates(
        _response(_candidate(start=2.0, end=62.0)),
        transcript,
        65.278345,
        single_continuous_output=True,
    )
    assert len(accepted.candidates) == 1
    assert accepted.candidates[0].start == 2.0
    assert accepted.candidates[0].end == 62.0

    with pytest.raises(SelectionError, match="one continuous candidate"):
        correct_candidates(
            _response(
                _candidate(start=0.0, end=30.0),
                _candidate(start=35.0, end=65.278345),
            ),
            transcript,
            65.278345,
            single_continuous_output=True,
        )


def test_full_source_policy_does_not_mistake_an_unrelated_continuous_description() -> None:
    prompt = build_selection_prompt(
        _visual_only_transcript(),
        "Find a continuous explanation if one is useful.",
        "Tone: continuous and conversational",
    )

    assert "HARD USER CONSTRAINT" not in prompt


def test_full_source_policy_does_not_expand_an_unrelated_no_cut_instruction() -> None:
    prompt = build_selection_prompt(
        _visual_only_transcript(),
        "Do not cut words off at speech boundaries.",
        "Constraints: Captions must not cut off words",
    )

    assert "HARD USER CONSTRAINT" not in prompt


def test_long_transcript_prompt_uses_ordered_verbatim_full_timeline_sampling() -> None:
    words = [
        TranscriptWord(text=f" word{index}", start=float(index), end=float(index) + 0.5)
        for index in range(1_300)
    ]
    transcript = TranscriptDocument(
        model="small.en",
        language="en",
        duration_seconds=1_300,
        segments=[
            TranscriptSegment(
                start=0,
                end=1_299.5,
                text="Long transcript fixture.",
                words=words,
            )
        ],
    )

    prompt = build_selection_prompt(transcript, "Preserve the complete useful sequence.")

    assert "deterministic set of ordered verbatim windows spanning the complete source" in prompt
    assert "[0.00-0.50] word0" in prompt
    assert "[1299.00-1299.50] word1299" in prompt
    assert prompt.count("\n[") <= 1_200

    result = correct_candidates(
        _response(_candidate(start=0.0, end=1_299.5)),
        transcript,
        1_300,
    )
    assert len(result.candidates) == 1
    assert len(result.candidates[0].transcript) > 10_000


def test_selection_does_not_apply_a_six_candidate_quota() -> None:
    response = GeminiSelectionResponse(
        candidates=[
            GeminiCandidate(
                coarse_start=index * 21.0,
                coarse_end=index * 21.0 + 20.0,
                title=f"Moment {index + 1}",
                reason="A complete visual moment.",
                scores=_scores(),
            )
            for index in range(7)
        ],
        insufficient_reason=None,
    )
    transcript = TranscriptDocument(
        model="visual-only",
        language="und",
        duration_seconds=180,
        segments=[],
    )

    result = correct_candidates(response, transcript, 180)

    assert len(result.candidates) == 7
    assert result.candidates[-1].id == "clip-07"


def test_visual_only_prompt_and_correction_keep_valid_gemini_source_timestamps() -> None:
    prompt = build_selection_prompt(_visual_only_transcript(), "Find the clearest on-screen workflow.")
    corrected = correct_candidates(_response(_candidate(start=11.2, end=33.1)), _visual_only_transcript(), 80.0)

    assert "no usable spoken transcript" in prompt
    assert "Do not infer or return speech or caption text" in prompt
    assert len(corrected.candidates) == 1
    candidate = corrected.candidates[0]
    assert candidate.start == 11.2
    assert candidate.end == 33.1
    assert candidate.transcript == ""


def test_proxy_command_is_bounded_h264_aac_without_a_shell(tmp_path: Path) -> None:
    source_path = tmp_path / "source.mp4"
    proxy_path = tmp_path / "analysis-proxy.mp4"
    source_path.write_bytes(b"source")
    commands: list[list[str]] = []

    def runner(command, *_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        Path(command[-1]).write_bytes(b"proxy")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    create_analysis_proxy(source_path, proxy_path, duration_seconds=61, runner=runner)

    assert proxy_path.read_bytes() == b"proxy"
    assert commands[0][0] == "ffmpeg"
    assert any("force_original_aspect_ratio=decrease" in argument for argument in commands[0])
    assert "libx264" in commands[0]
    assert "aac" in commands[0]
    assert "2500k" in commands[0]


def test_gemini_file_client_uploads_waits_uses_schema_and_deletes(tmp_path: Path) -> None:
    proxy_path = tmp_path / "analysis-proxy.mp4"
    proxy_path.write_bytes(b"proxy")
    calls: dict[str, object] = {"deleted": []}
    payload = json.dumps(_response(_candidate()).model_dump(mode="json"))

    class Files:
        def upload(self, *, file: Path):
            calls["uploaded"] = file
            return SimpleNamespace(name="files/test", uri="gemini://test", mime_type="video/mp4", state="PROCESSING")

        def get(self, *, name: str):
            calls["got"] = name
            return SimpleNamespace(name=name, uri="gemini://test", mime_type="video/mp4", state="ACTIVE")

        def delete(self, *, name: str):
            calls["deleted"].append(name)

    class Interactions:
        def create(self, **kwargs):
            calls["interaction"] = kwargs
            return SimpleNamespace(output_text=payload)

    fake_client = SimpleNamespace(files=Files(), interactions=Interactions())
    client = GeminiFileSelectionClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: fake_client,
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    result = client.analyze(proxy_path, "Current video-specific prompt")

    assert result.response.candidates[0].title == "A complete explanation"
    assert result.deletion_warning is None
    assert calls["uploaded"] == proxy_path
    assert calls["got"] == "files/test"
    assert calls["deleted"] == ["files/test"]
    interaction = calls["interaction"]
    assert interaction["model"] == "gemini-test"
    assert interaction["input"][0]["uri"] == "gemini://test"
    assert interaction["input"][1]["text"] == "Current video-specific prompt"
    assert interaction["response_format"]["schema"]["additionalProperties"] is False


def test_gemini_file_client_returns_deletion_warning_after_valid_analysis(tmp_path: Path) -> None:
    proxy_path = tmp_path / "analysis-proxy.mp4"
    proxy_path.write_bytes(b"proxy")
    payload = json.dumps(_response(_candidate()).model_dump(mode="json"))

    class Files:
        def upload(self, *, file: Path):
            return SimpleNamespace(name="files/test", uri="gemini://test", mime_type="video/mp4", state="ACTIVE")

        def delete(self, *, name: str):
            raise RuntimeError("delete failed")

    class Interactions:
        def create(self, **_kwargs):
            return SimpleNamespace(output_text=payload)

    client = GeminiFileSelectionClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    result = client.analyze(proxy_path, "prompt")

    assert result.deletion_warning is not None
    assert "deletion" in result.deletion_warning.lower()


def test_gemini_file_client_attempts_remote_deletion_after_analysis_failure(tmp_path: Path) -> None:
    proxy_path = tmp_path / "analysis-proxy.mp4"
    proxy_path.write_bytes(b"proxy")
    deleted: list[str] = []

    class Files:
        def upload(self, *, file: Path):
            return SimpleNamespace(name="files/test", uri="gemini://test", mime_type="video/mp4", state="ACTIVE")

        def delete(self, *, name: str):
            deleted.append(name)

    class Interactions:
        def create(self, **_kwargs):
            raise RuntimeError("network failure")

    client = GeminiFileSelectionClient(
        api_key="test-key",
        model_name="gemini-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
        sleeper=lambda _seconds: None,
        clock=lambda: 0.0,
    )

    with pytest.raises(GeminiSelectionError, match="could not be completed"):
        client.analyze(proxy_path, "prompt")

    assert deleted == ["files/test"]


def test_selection_service_persists_remote_analysis_and_local_candidates(settings, monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "not-stored-in-project")
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.source.duration_seconds = 80.0
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION]
    store.save(project)
    transcript = _transcript()
    write_json_atomic(transcript_path(project_dir), transcript.model_dump(mode="json"))
    captured: dict[str, object] = {}

    class FakeSelectionClient:
        def scale_processing_timeout(self, duration_seconds: float) -> None:
            captured["processing_duration"] = duration_seconds

        def analyze(self, proxy_path: Path, prompt: str) -> GeminiAnalysisResult:
            captured["proxy"] = proxy_path
            captured["prompt"] = prompt
            return GeminiAnalysisResult(response=_response(_candidate()))

    def proxy_runner(command, *_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        Path(command[-1]).write_bytes(b"proxy")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    service = SelectionService(
        store,
        settings,
        client_factory=lambda api_key, model: FakeSelectionClient(),
        runner=proxy_runner,
    )

    started, should_run = service.begin(project_id)
    completed = service.run_started(project_id)

    assert started.status is ProjectStatus.ANALYZING
    assert should_run is True
    assert completed.status is ProjectStatus.REVIEW
    assert completed.active_stage is None
    assert [candidate.id for candidate in completed.candidates] == ["clip-01"]
    assert completed.candidates[0].framing_mode is None
    assert Stage.SELECTION in completed.completed_stages
    assert Stage.BOUNDARIES in completed.completed_stages
    assert analysis_path(project_dir).is_file()
    assert not analysis_proxy_path(project_dir).exists()
    assert "not-stored-in-project" not in (project_dir / "project.json").read_text(encoding="utf-8")
    assert "User request" in captured["prompt"]
    assert captured["processing_duration"] == 80.0


def test_selection_service_refuses_to_split_an_explicit_single_continuous_plan(
    settings,
    monkeypatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "not-stored-in-project")
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.source.duration_seconds = 80.0
    project.request.strategy_summary = (
        "Constraints: Keep as a single continuous video (do not slice it into clips)\n"
        "Duration guidance: Full length continuous video"
    )
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION]
    store.save(project)
    write_json_atomic(transcript_path(project_dir), _transcript().model_dump(mode="json"))

    class SplittingClient:
        def analyze(self, _proxy_path: Path, prompt: str) -> GeminiAnalysisResult:
            assert "HARD USER CONSTRAINT" in prompt
            return GeminiAnalysisResult(
                response=_response(
                    _candidate(start=0.0, end=35.0),
                    _candidate(start=40.0, end=80.0),
                )
            )

    def proxy_runner(command, *_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        Path(command[-1]).write_bytes(b"proxy")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    service = SelectionService(
        store,
        settings,
        client_factory=lambda _api_key, _model: SplittingClient(),
        runner=proxy_runner,
    )

    service.begin(project_id)
    failed = service.run_started(project_id)

    assert failed.status is ProjectStatus.FAILED
    assert failed.candidates == []
    assert failed.error is not None
    assert "one continuous candidate" in failed.error


def test_selection_service_keeps_deletion_warning_in_local_project_state(settings, monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.source.duration_seconds = 80.0
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION]
    store.save(project)
    write_json_atomic(transcript_path(project_dir), _transcript().model_dump(mode="json"))

    class FakeSelectionClient:
        def analyze(self, _proxy_path: Path, _prompt: str) -> GeminiAnalysisResult:
            return GeminiAnalysisResult(
                response=_response(_candidate()),
                deletion_warning="Gemini analysis completed, but deletion of its temporary remote file could not be confirmed.",
            )

    def proxy_runner(command, *_args, **_kwargs) -> subprocess.CompletedProcess[str]:
        Path(command[-1]).write_bytes(b"proxy")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    service = SelectionService(
        store,
        settings,
        client_factory=lambda _api_key, _model: FakeSelectionClient(),
        runner=proxy_runner,
    )

    service.begin(project_id)
    completed = service.run_started(project_id)

    assert completed.status is ProjectStatus.REVIEW
    assert any("deletion" in warning.lower() for warning in completed.warnings)


def test_selection_requires_key_only_when_selection_is_requested(settings) -> None:
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    (project_dir / "source.mp4").write_bytes(b"source")
    project = project_state(project_id)
    project.completed_stages = [Stage.INTAKE, Stage.TRANSCRIPTION]
    store.save(project)
    write_json_atomic(transcript_path(project_dir), _transcript().model_dump(mode="json"))
    service = SelectionService(store, settings)

    with pytest.raises(SelectionError, match="GEMINI_API_KEY"):
        service.begin(project_id)


def test_selection_persists_only_sanitized_quota_diagnostics(settings) -> None:
    store = ProjectStore(settings)
    project_id, _project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    store.save(project_state(project_id))
    service = SelectionService(store, settings)

    failed = service._record_failure(
        project_id,
        "Gemini quota is currently exhausted for this API key. Check billing and retry.",
    )

    assert failed.last_provider_failure is not None
    assert failed.last_provider_failure.operation == "clip_selection"
    assert failed.last_provider_failure.http_status == 429
    assert failed.last_provider_failure.category.value == "quota_or_rate_limit"
    serialized = failed.last_provider_failure.model_dump_json()
    assert "api key" not in serialized.casefold()
    assert "prompt" not in serialized.casefold()
