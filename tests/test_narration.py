from __future__ import annotations

import hashlib
import base64
import json
from pathlib import Path
from types import SimpleNamespace

from resono_clipper.editorial import EditorialLedgerService
from resono_clipper.models import (
    CandidateDecision,
    CaptionMode,
    ClipCandidate,
    FramingMode,
    CaptionPlacement,
    NarrationBeat,
    NarrationPlan,
    NarrationRequest,
    NarrationVoice,
    ProjectStatus,
    RevisionEvidence,
    RevisionEvidenceKind,
    RevisionEvidenceSupport,
    FrameSectionReason,
    SourceFrameManifest,
    SourceFrameSection,
    ScoreDimensions,
    TranscriptWord,
)
from resono_clipper.narration import (
    GeminiFileNarrationDirector,
    GeminiNaturalTTSClient,
    NarrationError,
    NarrationCorrectionResult,
    NarrationPlanResult,
    NarrationService,
    TTSRequestBudget,
    TTSResult,
    _provider_failure_message,
    _recover_timed_tts,
    _synthesize_timed_beats,
    narration_plan_response_schema,
    validate_narration_plan,
    write_pcm_wav,
)
from resono_clipper.projects import ProjectStore, write_json_atomic
from resono_clipper.reframe import FramingPlan
from resono_clipper.render import build_preview_command
from resono_clipper.captions import TimedNarrationCaption, write_timed_narration_captions
from resono_clipper.transcribe import NoUsableSpeechError, transcript_path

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


def _project_with_editorial(settings, monkeypatch, *, has_audio: bool = False):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    store = ProjectStore(settings)
    project_id, project_dir = store.create_project_directory(id_factory=lambda: "abcdef123456")
    source_bytes = b"original source bytes"
    (project_dir / "source.mp4").write_bytes(source_bytes)
    (project_dir / "previews" / "clip-01.mp4").write_bytes(b"existing preview")
    project = project_state(project_id)
    project.source.sha256 = hashlib.sha256(source_bytes).hexdigest()
    project.source.duration_seconds = 80
    project.source.has_audio = has_audio
    project.candidates = [_candidate()]
    store.save(project)
    write_json_atomic(
        transcript_path(project_dir),
        {"schema_version": 1, "model": "none", "language": "none", "duration_seconds": 80, "segments": []},
    )
    ledger = EditorialLedgerService(store)
    ledger.initialize_candidate(project_id, "clip-01")
    return store, project_id, project_dir, ledger


def _plan() -> NarrationPlan:
    beats = [
        NarrationBeat(
            source_start=10,
            source_end=20,
            spoken_text="Start with one photo, then let the cataloging workflow identify every visible estate-sale item and prepare for careful review.",
            caption_text="the cataloging workflow identify every",
            emphasized_text="cataloging",
            placement=CaptionPlacement.TOP,
        ),
        NarrationBeat(
            source_start=20,
            source_end=30,
            spoken_text="Review every result on screen, correct important details, save the record, and keep estate-sale catalog moving forward with confidence.",
            caption_text="Review every result on screen",
            emphasized_text="Review",
            placement=CaptionPlacement.BOTTOM,
        ),
        NarrationBeat(
            source_start=30,
            source_end=40,
            spoken_text="Choose the items that need research next, so your team can focus on decisions that matter most for customers.",
            caption_text="items that need research next",
            emphasized_text="research",
            placement=CaptionPlacement.TOP,
        ),
        NarrationBeat(
            source_start=40,
            source_end=50,
            spoken_text="Finish with a clear catalog your estate-sale business can use for the next practical customer step today with confidence.",
            caption_text="clear catalog your estate-sale business",
            emphasized_text="catalog",
            placement=CaptionPlacement.BOTTOM,
        ),
    ]
    return NarrationPlan(
        script=" ".join(beat.spoken_text for beat in beats),
        delivery_instruction="Speak warmly and confidently at a natural pace, with a short pause after the opening hook.",
        voice=NarrationVoice.KORE,
        rationale="The script names only the visible workflow and gives the screen demo a clear opening explanation.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=10,
                end=50,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=beats,
    )


def test_narration_service_creates_versioned_audio_preview_and_approved_output(settings, monkeypatch) -> None:
    store, project_id, project_dir, ledger = _project_with_editorial(settings, monkeypatch, has_audio=False)
    captured: dict[str, object] = {}

    class FakeDirector:
        def plan(self, manifest: SourceFrameManifest, frame_paths: list[Path], prompt: str, use_current_research: bool) -> NarrationPlanResult:
            captured["manifest"] = manifest
            captured["frames"] = frame_paths
            captured["prompt"] = prompt
            captured["research"] = use_current_research
            plan = _plan()
            beats = []
            for beat in plan.beats:
                section_ids = [
                    section.id
                    for section in manifest.sections
                    if section.source_end > beat.source_start and section.source_start < beat.source_end
                ]
                beats.append(beat.model_copy(update={"section_ids": section_ids, "visible_action": "Visible workflow step"}))
            return NarrationPlanResult(plan=plan.model_copy(update={"beats": beats}))

    class FakeTTS:
        def synthesize(self, script: str, delivery_instruction: str, voice: NarrationVoice) -> TTSResult:
            captured.setdefault("scripts", []).append(script)
            captured.setdefault("deliveries", []).append(delivery_instruction)
            captured["voice"] = voice
            seconds = (9.2, 9.2, 9.2, 9.5)[len(captured["scripts"]) - 1]
            return TTSResult(pcm=b"\x00\x00" * int(24_000 * seconds))

    class FakeRenderer:
        def render(self, _source, _candidate, _framing, _subtitles, output, _log, **kwargs):
            captured["preview_kwargs"] = kwargs
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"narrated preview")

    class FakeFullRenderer:
        def render(self, _source, _candidate, _framing, _subtitles, output, _log, **kwargs):
            captured["full_kwargs"] = kwargs
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"narrated final")

    class NoNarrationWords:
        def transcribe(self, _audio_path, _model_name):
            raise NoUsableSpeechError("No usable English speech was detected in this video.")

    def proxy_runner(command, *_args, **_kwargs):
        Path(command[-1]).write_bytes(b"bounded proxy")
        return SimpleNamespace()

    service = NarrationService(
        store,
        settings,
        ledger_service=ledger,
        director_factory=lambda _key, _model: FakeDirector(),
        tts_factory=lambda _key, _model: FakeTTS(),
        runner=proxy_runner,
        framing_analyzer=lambda _source, _candidate, source: FramingPlan(
            mode="fit_blur", source_width=source.width, source_height=source.height
        ),
        renderer=FakeRenderer(),
        full_renderer=FakeFullRenderer(),
        narration_transcriber=NoNarrationWords(),
    )

    request = NarrationRequest(use_current_research=True)
    disclosure = service.disclosure(project_id, "clip-01", request)
    started, should_run = service.begin(project_id, "clip-01", request)
    completed = service.run_started(project_id, "clip-01", request)
    history = ledger.load_history(project_id, "clip-01")

    assert disclosure.use_current_research is True
    assert (disclosure.source_start, disclosure.source_end) == (10, 50)
    assert should_run is True and started.active_stage.value == "narration"
    assert completed.status is ProjectStatus.REVIEW and completed.error is None
    assert history is not None
    draft = history.versions[-1].narration_drafts[-1]
    assert (project_dir / draft.artifacts.audio_path).is_file()
    assert (project_dir / draft.artifacts.caption_path).is_file()
    assert (project_dir / draft.artifacts.preview_path).read_bytes() == b"narrated preview"
    assert captured["voice"] is NarrationVoice.KORE
    assert len(captured["scripts"]) == 4
    assert captured["research"] is True
    assert len(captured["manifest"].sections) >= 2
    assert all(path.is_file() for path in captured["frames"])
    assert captured["preview_kwargs"]["has_audio"] is False
    assert (project_dir / draft.artifacts.preview_path).name.endswith("narration-1.mp4")

    export_started, export_should_run = service.begin_final_export(project_id, "clip-01", draft.id)
    exported = service.run_final_export(project_id, "clip-01", draft.id)
    exported_history = ledger.load_history(project_id, "clip-01")

    assert export_should_run is True and export_started.status is ProjectStatus.RENDERING
    assert exported.status is ProjectStatus.COMPLETE and exported.error is None
    assert exported_history is not None
    output_path = exported_history.versions[-1].narration_drafts[-1].artifacts.output_path
    assert output_path == "outputs/clip-01-v1-narration-1.mp4"
    assert (settings.output_dir / project_id / "clip-01-v1-narration-1.mp4").read_bytes() == b"narrated final"
    assert captured["full_kwargs"]["narration_path"].is_file()


def test_narration_self_correction_uses_active_session_and_saves_the_lesson(settings, monkeypatch) -> None:
    store, project_id, project_dir, ledger = _project_with_editorial(settings, monkeypatch, has_audio=False)
    captured: dict[str, object] = {}

    def with_sections(plan: NarrationPlan, manifest: SourceFrameManifest) -> NarrationPlan:
        beats = []
        for beat in plan.beats:
            section_ids = [
                section.id
                for section in manifest.sections
                if section.source_end > beat.source_start and section.source_start < beat.source_end
            ]
            beats.append(beat.model_copy(update={"section_ids": section_ids, "visible_action": "Visible workflow step"}))
        return plan.model_copy(update={"beats": beats})

    class CorrectingDirector:
        def plan(self, manifest, _frame_paths, _prompt, _use_current_research):
            initial = _plan()
            first = initial.beats[0].model_copy(update={"spoken_text": initial.beats[0].spoken_text + " now"})
            invalid = initial.model_copy(update={"beats": [first, *initial.beats[1:]]})
            return NarrationPlanResult(plan=with_sections(invalid, manifest), interaction_id="first-turn")

        def correct(self, previous_interaction_id, prompt):
            captured["previous_interaction_id"] = previous_interaction_id
            captured["correction_prompt"] = prompt
            manifest = captured["manifest"]
            return NarrationCorrectionResult(
                plan=with_sections(_plan(), manifest),
                failure_explanation="The first beat used twenty words in a ten-second screen moment, exceeding the local pacing contract.",
                reusable_prompt_instruction="Keep every nine-to-eleven-second beat to seventeen through nineteen natural spoken words.",
                interaction_id="second-turn",
            )

    class NaturalTTS:
        def synthesize(self, _script, _delivery, _voice):
            return TTSResult(pcm=b"\x00\x00" * int(24_000 * 9.2))

    class FakeRenderer:
        def render(self, _source, _candidate, _framing, _subtitles, output, _log, **_kwargs):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"corrected preview")

    class NoNarrationWords:
        def transcribe(self, _audio_path, _model_name):
            raise NoUsableSpeechError("No generated-word alignment is needed for this test.")

    def proxy_runner(command, *_args, **_kwargs):
        Path(command[-1]).write_bytes(b"bounded proxy")
        return SimpleNamespace()

    director = CorrectingDirector()
    original_plan = director.plan

    def plan_and_capture(*args, **kwargs):
        result = original_plan(*args, **kwargs)
        captured["manifest"] = args[0]
        return result

    director.plan = plan_and_capture  # type: ignore[method-assign]
    service = NarrationService(
        store,
        settings,
        ledger_service=ledger,
        director_factory=lambda _key, _model: director,
        tts_factory=lambda _key, _model: NaturalTTS(),
        runner=proxy_runner,
        framing_analyzer=lambda _source, _candidate, source: FramingPlan(
            mode="fit_blur", source_width=source.width, source_height=source.height
        ),
        renderer=FakeRenderer(),
        narration_transcriber=NoNarrationWords(),
    )

    service.begin(project_id, "clip-01", NarrationRequest())
    completed = service.run_started(project_id, "clip-01", NarrationRequest())
    history = ledger.load_history(project_id, "clip-01")

    assert completed.status is ProjectStatus.REVIEW and completed.error is None
    assert captured["previous_interaction_id"] == "first-turn"
    assert "Local gate failure:" in captured["correction_prompt"]
    assert history is not None
    draft = history.versions[-1].narration_drafts[-1]
    assert draft.artifacts.correction_record_path is not None
    record = json.loads((project_dir / draft.artifacts.correction_record_path).read_text(encoding="utf-8"))
    assert record["outcome"] == "accepted_for_render"
    assert record["attempts"][0]["local_gate_failure"].startswith("Gemini did not write enough narration")
    assert "twenty words" in record["attempts"][0]["gemini_failure_explanation"]
    assert "seventeen through nineteen" in record["attempts"][0]["reusable_prompt_instruction"]
    learning = service.learning_record(project_id, "clip-01", draft.id)
    assert learning["available"] is True
    assert learning["attempts"][0]["gemini_failure_explanation"] == record["attempts"][0]["gemini_failure_explanation"]
    assert "previous_interaction_id" not in json.dumps(learning)


def test_narration_validator_rejects_an_overlong_script_and_outside_evidence(settings) -> None:
    project = project_state()
    project.source.duration_seconds = 80
    from resono_clipper.models import RevisionArtifacts, RevisionVersion, EditorialBrief

    revision = RevisionVersion(
        id="clip-01-v1",
        source_sha256=project.source.sha256,
        source_start=10,
        source_end=20,
        decision_summary="Initial version.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    overlong = _plan().model_copy(
        update={
            "script": "word " * 80,
            "evidence": [
                RevisionEvidence(
                    kind=RevisionEvidenceKind.VISUAL,
                    start=9,
                    end=12,
                    supports=RevisionEvidenceSupport.NARRATION,
                )
            ],
        }
    )

    try:
        validate_narration_plan(project, revision, EditorialBrief(), NarrationRequest(), overlong)
    except NarrationError as error:
        assert "does not fit" in str(error)
    else:
        raise AssertionError("The narration validator accepted an overlong script.")


def test_local_tts_wav_and_ffmpeg_command_keep_narration_separate_from_source_audio(tmp_path: Path) -> None:
    wav_path = tmp_path / "voice.wav"
    assert write_pcm_wav(wav_path, b"\x00\x00" * 24_000) == 1.0
    assert wav_path.is_file()

    candidate = _candidate().model_copy(update={"framing_mode": FramingMode.FIT_BLUR})
    plan = FramingPlan(mode=FramingMode.FIT_BLUR, source_width=1280, source_height=720)
    command = build_preview_command(
        tmp_path / "source.mp4",
        candidate,
        plan,
        tmp_path / "captions.ass",
        tmp_path / "preview.mp4",
        has_audio=True,
        narration_path=wav_path,
    )

    assert command.count("-i") == 2
    filters = command[command.index("-filter_complex") + 1]
    assert "[1:a]" in filters and "amix=inputs=2" in filters and "volume=0.18" in filters


def test_timed_beats_reject_dead_air_and_write_clean_caption_track(tmp_path: Path) -> None:
    from resono_clipper.models import RevisionArtifacts, RevisionVersion

    revision = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=50,
        decision_summary="Initial version.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )

    class ShortTTS:
        def synthesize(self, _script, _delivery, _voice):
            return TTSResult(pcm=b"\x00\x00" * 24_000)

    try:
        _synthesize_timed_beats(ShortTTS(), revision, _plan())
    except NarrationError as error:
        assert "dead-air gap" in str(error)
    else:
        raise AssertionError("A narration with long dead-air gaps was accepted.")

    caption_path = tmp_path / "timed.ass"
    write_timed_narration_captions(
        [
            TimedNarrationCaption(
                start=0.3,
                end=4.2,
                text="Review each result on screen",
                emphasized_text="Review",
                placement=CaptionPlacement.TOP,
                spoken_text="Review each result on screen",
            )
        ],
        caption_path,
    )
    text = caption_path.read_text(encoding="utf-8")
    assert "TimedCaptionTop" in text and "Cantarell" in text and "Review" in text and "WrapStyle: 0" in text


def test_model_selected_caption_choreography_is_audio_bound_and_can_be_none(tmp_path: Path) -> None:
    no_text_beat = NarrationBeat(
        source_start=0,
        source_end=10,
        spoken_text="This visual moment is clearer without a separate text overlay for the viewer right now.",
        caption_text="",
        emphasized_text="",
        placement=CaptionPlacement.BOTTOM,
        caption_mode=CaptionMode.NONE,
    )
    assert no_text_beat.caption_text == "" and no_text_beat.caption_mode is CaptionMode.NONE

    words = (
        TranscriptWord(text="Review", start=1.0, end=1.3),
        TranscriptWord(text="each", start=1.3, end=1.6),
        TranscriptWord(text="result", start=1.6, end=2.0),
    )
    sequence_path = tmp_path / "sequence.ass"
    write_timed_narration_captions(
        [
            TimedNarrationCaption(
                start=0.5,
                end=4.0,
                text="Review each result",
                emphasized_text="Review",
                placement=CaptionPlacement.TOP,
                mode=CaptionMode.WORD_SEQUENCE,
                spoken_text="Review each result on screen",
                spoken_words=words,
            ),
            TimedNarrationCaption(
                start=4.0,
                end=6.0,
                text="",
                emphasized_text="",
                placement=CaptionPlacement.BOTTOM,
                mode=CaptionMode.NONE,
                spoken_text="No overlay here",
            ),
        ],
        sequence_path,
    )
    content = sequence_path.read_text(encoding="utf-8")
    assert content.count("Dialogue:") == 3
    assert "0:00:01.00,0:00:01.30" in content
    assert "0:00:01.60,0:00:02.00" in content
    assert "No overlay here" not in content


def test_timed_tts_never_hides_a_second_provider_reread() -> None:
    calls: list[str] = []

    class RetryingTTS:
        def synthesize(self, _script, delivery, _voice):
            calls.append(delivery)
            return TTSResult(pcm=b"\x00\x00" * int(24_000 * 9.5))

    beat = _plan().beats[0]
    result = _recover_timed_tts(RetryingTTS(), _plan(), beat, 9.85, TTSResult(pcm=b"\x00\x00" * (24_000 * 5)))

    assert calls == []
    assert result.pcm == b"\x00\x00" * (24_000 * 5)


def test_timed_tts_reuses_unchanged_beats_inside_the_visible_budget() -> None:
    from resono_clipper.models import RevisionArtifacts, RevisionVersion

    revision = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=50,
        decision_summary="Initial version.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    calls: list[str] = []

    class CountingTTS:
        def synthesize(self, script, _delivery, _voice):
            calls.append(script)
            return TTSResult(pcm=b"\x00\x00" * int(24_000 * 9.2))

    cache: dict[tuple[str, str, str], TTSResult] = {}
    budget = TTSRequestBudget()
    _synthesize_timed_beats(CountingTTS(), revision, _plan(), cache=cache, budget=budget)
    _synthesize_timed_beats(CountingTTS(), revision, _plan(), cache=cache, budget=budget)

    assert len(calls) == 4
    assert budget.used == 4
    assert len(cache) == 4


def test_gemini_director_uses_image_only_strict_request(tmp_path: Path) -> None:
    captured: dict[str, object] = {}

    class FakeInteractions:
        def create(self, **options):
            captured["options"] = options
            return SimpleNamespace(output_text=_plan().model_dump_json(), usage=None, steps=[])

    client = SimpleNamespace(interactions=FakeInteractions())
    image = tmp_path / "source.jpg"
    image.write_bytes(b"image")
    manifest = SourceFrameManifest(
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=50,
        sections=[
            SourceFrameSection(
                id="section-01", source_start=10, source_end=30, candidate_start=0, candidate_end=20,
                sample_source_time=10.5, source_frame_path="editorial/frames/clip-01-v1/source-section-01.jpg",
                selection_reason=FrameSectionReason.OPENING,
            ),
            SourceFrameSection(
                id="section-02", source_start=30, source_end=50, candidate_start=20, candidate_end=40,
                sample_source_time=49.5, source_frame_path="editorial/frames/clip-01-v1/source-section-02.jpg",
                selection_reason=FrameSectionReason.CLOSING,
            ),
        ],
    )
    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: client,
    )

    result = director.plan(manifest, [image, image], "Make one source-grounded narration plan.", use_current_research=True)

    options = captured["options"]
    assert result.plan.script == _plan().script
    assert options["generation_config"] == {"thinking_level": "high"}
    assert options["tools"] == [{"type": "google_search"}]
    assert options["input"][0]["type"] == "text"
    assert [item["type"] for item in options["input"][1:]] == ["image", "image"]
    assert options["response_format"]["schema"]["additionalProperties"] is False
    assert "beats" in options["response_format"]["schema"]["required"]
    beat_schema = options["response_format"]["schema"]["properties"]["beats"]["items"]
    assert "section_ids" in beat_schema["required"] and "visible_action" in beat_schema["required"]
    assert "beats" in narration_plan_response_schema()["required"]


def test_gemini_director_continues_the_same_interaction_for_a_self_correction() -> None:
    captured: dict[str, object] = {}

    class FakeInteractions:
        def create(self, **options):
            captured["options"] = options
            payload = {
                "failure_explanation": "The prior first beat exceeded its allowed spoken-word range for the visible duration.",
                "reusable_prompt_instruction": "Limit every beat to the required spoken-word range before proposing captions.",
                "plan": _plan().model_dump(mode="json"),
            }
            return SimpleNamespace(id="second-turn", output_text=json.dumps(payload), usage=None)

    client = SimpleNamespace(interactions=FakeInteractions())
    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: client,
    )

    result = director.correct("first-turn", "The local gate rejected your first beat. Correct it.")

    options = captured["options"]
    assert options["previous_interaction_id"] == "first-turn"
    assert options["input"] == [{"type": "text", "text": "The local gate rejected your first beat. Correct it."}]
    assert options["generation_config"] == {"thinking_level": "high"}
    assert result.interaction_id == "second-turn"
    assert "spoken-word range" in result.failure_explanation
    assert result.plan.script == _plan().script


def test_gemini_tts_decodes_audio_and_rejects_an_empty_provider_result() -> None:
    pcm = b"\x00\x00" * 48

    class GoodInteractions:
        def create(self, **options):
            assert options["response_format"] == {"type": "audio"}
            assert options["generation_config"] == {"speech_config": [{"voice": "Kore"}]}
            return SimpleNamespace(output_audio=SimpleNamespace(data=base64.b64encode(pcm).decode("ascii")), usage=None)

    good_client = SimpleNamespace(interactions=GoodInteractions())
    tts = GeminiNaturalTTSClient("test-key", "gemini-tts-test", client_factory=lambda **_kwargs: good_client)
    assert tts.synthesize("A short exact script.", "Speak naturally.", NarrationVoice.KORE).pcm == pcm

    empty_client = SimpleNamespace(interactions=SimpleNamespace(create=lambda **_kwargs: SimpleNamespace(output_audio=None)))
    empty_tts = GeminiNaturalTTSClient("test-key", "gemini-tts-test", client_factory=lambda **_kwargs: empty_client)
    try:
        empty_tts.synthesize("A short exact script.", "Speak naturally.", NarrationVoice.KORE)
    except NarrationError as error:
        assert "usable narration audio" in str(error)
    else:
        raise AssertionError("An empty Gemini TTS result was accepted.")


def test_provider_quota_failure_is_actionable_without_exposing_request_details() -> None:
    message = _provider_failure_message(
        RuntimeError("Error code: 429 - quota exceeded; too_many_requests"),
        "create a narration draft",
    )

    assert "quota is currently exhausted" in message
    assert "No video was changed" in message
    assert "too_many_requests" not in message
