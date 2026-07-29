from __future__ import annotations

from array import array
import hashlib
import base64
import json
import math
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from resono_clipper.editorial import ContextWindow, EditorialLedgerService
from resono_clipper.frame_manifest import manifest_windows
from resono_clipper.models import (
    CandidateDecision,
    CaptionMode,
    ClipCandidate,
    FramingMode,
    CaptionPlacement,
    EditorialBrief,
    NarrationBeat,
    NarrationAlignmentStatus,
    NarrationPlan,
    NarrationRequest,
    NarrationSegmentKind,
    NarrationTimebase,
    NarrationVoice,
    ProjectStatus,
    RevisionArtifacts,
    RevisionEvidence,
    RevisionEvidenceKind,
    RevisionEvidenceSupport,
    RevisionVersion,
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
    NarrationVideoWindowRequest,
    TTSRequestBudget,
    TTSResult,
    _canonicalize_timed_evidence,
    _bounded_narration_transcript_lines,
    _load_failed_narration_resolution,
    _provider_failure_message,
    _recover_timed_tts,
    _reconcile_measured_speech_tails,
    _synthesize_timed_beats,
    _write_narration_correction_record,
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


def _candidate_relative_plan() -> NarrationPlan:
    plan = _plan()
    return plan.model_copy(
        update={
            "schema_version": 3,
            "timebase": NarrationTimebase.CANDIDATE_RELATIVE,
            "beats": [
                beat.model_copy(
                    update={
                        "source_start": beat.source_start - 10,
                        "source_end": beat.source_end - 10,
                    }
                )
                for beat in plan.beats
            ],
        }
    )


def _semantic_plan(duration: float, boundaries: list[float]) -> NarrationPlan:
    beats = [
        NarrationBeat(
            source_start=start,
            source_end=end,
            spoken_text=f"Visible story segment {index} explains this exact screen action.",
            caption_text="",
            emphasized_text="",
            placement=CaptionPlacement.BOTTOM,
            caption_mode=CaptionMode.NONE,
            section_ids=[f"section-{index}"],
            visible_action=f"Visible action {index}",
        )
        for index, (start, end) in enumerate(
            zip(boundaries, [*boundaries[1:], duration], strict=True),
            start=1,
        )
    ]
    return NarrationPlan(
        schema_version=3,
        timebase=NarrationTimebase.SOURCE_ABSOLUTE,
        script=" ".join(beat.spoken_text for beat in beats),
        delivery_instruction="Speak clearly at a natural pace while following each visible action.",
        voice=NarrationVoice.KORE,
        rationale="The variable semantic sequence follows the complete visible source timeline.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=0,
                end=duration,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=beats,
    )


def test_narration_service_creates_versioned_audio_preview_and_approved_output(settings, monkeypatch) -> None:
    store, project_id, project_dir, ledger = _project_with_editorial(settings, monkeypatch, has_audio=False)
    captured: dict[str, object] = {}

    class FakeDirector:
        def plan(
            self,
            manifest: SourceFrameManifest,
            frame_paths: list[Path],
            prompt: str,
            use_current_research: bool,
            _video_requests=(),
        ) -> NarrationPlanResult:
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

        def verify(self, _plan, _video_requests):
            return (), ()

    class FakeTTS:
        def synthesize(self, script: str, delivery_instruction: str, voice: NarrationVoice) -> TTSResult:
            captured.setdefault("scripts", []).append(script)
            captured.setdefault("deliveries", []).append(delivery_instruction)
            captured["voice"] = voice
            seconds = 10.0
            return TTSResult(pcm=(array("h", [100]) * int(24_000 * seconds)).tobytes())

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
        def plan(self, manifest, _frame_paths, _prompt, _use_current_research, _video_requests=()):
            initial = _plan()
            first = initial.beats[0].model_copy(update={"spoken_text": initial.beats[0].spoken_text + " now"})
            invalid = initial.model_copy(update={"beats": [first, *initial.beats[1:]]})
            return NarrationPlanResult(plan=with_sections(invalid, manifest), interaction_id="first-turn")

        def correct(self, previous_interaction_id, prompt, video_requests=()):
            captured["previous_interaction_id"] = previous_interaction_id
            captured["correction_prompt"] = prompt
            captured["correction_video_requests"] = video_requests
            manifest = captured["manifest"]
            return NarrationCorrectionResult(
                plan=with_sections(_plan(), manifest),
                failure_explanation="The first speech interval changed without updating the exact joined plan script.",
                reusable_prompt_instruction="Build the script by joining the ordered speech interval text exactly once.",
                interaction_id="second-turn",
            )

        def verify(self, _plan, _video_requests):
            return (), ()

    class NaturalTTS:
        def synthesize(self, _script, _delivery, _voice):
            return TTSResult(pcm=(array("h", [100]) * int(24_000 * 10.0)).tobytes())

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
    assert captured["previous_interaction_id"] == ""
    assert "Exact local gate failure:" in captured["correction_prompt"]
    assert "Rejected structured plan:" in captured["correction_prompt"]
    assert "The complete original task" in captured["correction_prompt"]
    assert captured["correction_video_requests"]
    assert history is not None
    draft = history.versions[-1].narration_drafts[-1]
    assert draft.artifacts.correction_record_path is not None
    record = json.loads((project_dir / draft.artifacts.correction_record_path).read_text(encoding="utf-8"))
    assert record["outcome"] == "accepted_for_render"
    assert "does not exactly match" in record["attempts"][0]["local_gate_failure"]
    assert "changed without updating" in record["attempts"][0]["gemini_failure_explanation"]
    assert "joining the ordered speech" in record["attempts"][0]["reusable_prompt_instruction"]
    learning = service.learning_record(project_id, "clip-01", draft.id)
    assert learning["available"] is True
    assert learning["attempts"][0]["gemini_failure_explanation"] == record["attempts"][0]["gemini_failure_explanation"]
    assert "previous_interaction_id" not in json.dumps(learning)


def test_narration_validator_rejects_script_interval_mismatch(settings) -> None:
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
        assert "does not exactly match" in str(error)
    else:
        raise AssertionError("The narration validator accepted a script that did not match its speech intervals.")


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


def test_short_speech_pcm_is_padded_to_complete_timeline_and_writes_clean_caption_track(tmp_path: Path) -> None:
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
            return TTSResult(pcm=(array("h", [100]) * 24_000).tobytes())

    timed, composed, results = _synthesize_timed_beats(ShortTTS(), revision, _plan())
    assert len(results) == 4
    assert len(composed) == 40 * 24_000 * 2
    assert all(beat.actual_audio_duration_seconds == 1.0 for beat in timed.beats)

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


def test_semantic_timeline_supports_variable_counts_at_5_65_and_130_seconds() -> None:
    project = project_state()
    cases = [
        (5.0, [0.0]),
        (65.0, [0.0, 20.0, 45.0]),
        (130.0, [0.0, 25.0, 50.0, 75.0, 100.0, 125.0]),
    ]

    for duration, boundaries in cases:
        project.source.duration_seconds = duration
        version = RevisionVersion(
            id="clip-01-v1",
            source_sha256=project.source.sha256,
            source_start=0,
            source_end=duration,
            decision_summary="Variable-duration semantic fixture.",
            artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
        )
        plan = _semantic_plan(duration, boundaries)

        validate_narration_plan(
            project,
            version,
            EditorialBrief(),
            NarrationRequest(),
            plan,
        )
        class AudibleTTS:
            def synthesize(self, _script, _delivery, _voice):
                return TTSResult(pcm=(array("h", [100]) * 24_000).tobytes())

        timed, composed, results = _synthesize_timed_beats(AudibleTTS(), version, plan)
        assert len(timed.beats) == len(boundaries)
        assert len(results) == len(boundaries)
        assert len(composed) == math.ceil(duration * 24_000) * 2


def test_explicit_visual_silence_skips_tts_and_composes_exact_candidate_duration() -> None:
    version = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=22,
        decision_summary="Intentional-silence fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    speech_one = NarrationBeat(
        source_start=10,
        source_end=14,
        spoken_text="Show the first supported action.",
        caption_text="",
        emphasized_text="",
        placement=CaptionPlacement.BOTTOM,
        caption_mode=CaptionMode.NONE,
        section_ids=["section-1"],
        visible_action="The first control opens.",
    )
    silence = NarrationBeat(
        source_start=14,
        source_end=18,
        kind=NarrationSegmentKind.INTENTIONAL_SILENCE,
        spoken_text="",
        silence_reason="Let the completed visual transition remain clear.",
        caption_text="",
        emphasized_text="",
        placement=CaptionPlacement.BOTTOM,
        caption_mode=CaptionMode.NONE,
        section_ids=["section-2"],
        visible_action="The result animates into place.",
    )
    speech_two = NarrationBeat(
        source_start=18,
        source_end=22,
        spoken_text="Then confirm the final visible result.",
        caption_text="",
        emphasized_text="",
        placement=CaptionPlacement.BOTTOM,
        caption_mode=CaptionMode.NONE,
        section_ids=["section-3"],
        visible_action="The final result is visible.",
    )
    plan = NarrationPlan(
        schema_version=3,
        script=f"{speech_one.spoken_text} {speech_two.spoken_text}",
        delivery_instruction="Speak naturally and preserve the deliberate quiet visual transition.",
        voice=NarrationVoice.KORE,
        rationale="Speech explains the bookends while the visible transition carries itself.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=10,
                end=22,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=[speech_one, silence, speech_two],
    )
    calls: list[str] = []

    class AudibleTTS:
        def synthesize(self, script, _delivery, _voice):
            calls.append(script)
            return TTSResult(pcm=(array("h", [100]) * 24_000).tobytes())

    timed, composed, results = _synthesize_timed_beats(AudibleTTS(), version, plan)

    assert calls == [speech_one.spoken_text, speech_two.spoken_text]
    assert len(results) == 2
    assert len(composed) == 12 * 24_000 * 2
    assert timed.beats[1].actual_audio_duration_seconds is None
    assert timed.beats[1].scheduled_start_seconds == 4
    assert timed.beats[1].scheduled_end_seconds == 8
    assert set(composed[4 * 24_000 * 2 : 8 * 24_000 * 2]) == {0}


def test_semantic_timeline_rejects_any_gap_or_overlap_and_unjustified_silence() -> None:
    project = project_state()
    project.source.duration_seconds = 65
    version = RevisionVersion(
        id="clip-01-v1",
        source_sha256=project.source.sha256,
        source_start=0,
        source_end=65,
        decision_summary="Invalid semantic fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    plan = _semantic_plan(65, [0, 20, 45])

    for changed_start, expected in ((21.0, "uncovered"), (19.0, "overlapped")):
        changed = plan.beats[1].model_copy(update={"source_start": changed_start})
        invalid = plan.model_copy(update={"beats": [plan.beats[0], changed, plan.beats[2]]})
        try:
            validate_narration_plan(project, version, EditorialBrief(), NarrationRequest(), invalid)
        except NarrationError as error:
            assert expected in str(error)
        else:
            raise AssertionError("An incomplete semantic timeline passed validation.")

    unjustified = plan.beats[1].model_copy(
        update={
            "kind": NarrationSegmentKind.INTENTIONAL_SILENCE,
            "spoken_text": "",
            "silence_reason": "Pause here.",
            "caption_mode": CaptionMode.NONE,
            "visible_action": None,
        }
    )
    invalid = plan.model_copy(
        update={
            "script": f"{plan.beats[0].spoken_text} {plan.beats[2].spoken_text}",
            "beats": [plan.beats[0], unjustified, plan.beats[2]],
        }
    )
    try:
        validate_narration_plan(project, version, EditorialBrief(), NarrationRequest(), invalid)
    except NarrationError as error:
        assert "visibly justify" in str(error)
    else:
        raise AssertionError("An unjustified intentional-silence interval passed validation.")


def test_tts_work_budget_scales_by_speech_unit_and_rejects_empty_pcm() -> None:
    version = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=0,
        source_end=5,
        decision_summary="Work-budget fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    plan = _semantic_plan(5, [0])

    class EmptyTTS:
        def synthesize(self, _script, _delivery, _voice):
            return TTSResult(pcm=b"")

    try:
        _synthesize_timed_beats(EmptyTTS(), version, plan)
    except NarrationError as error:
        assert "invalid narration audio" in str(error)
    else:
        raise AssertionError("Empty Gemini PCM passed validation.")

    two_units = _semantic_plan(5, [0, 2.5])

    class AudibleTTS:
        def synthesize(self, _script, _delivery, _voice):
            return TTSResult(pcm=(array("h", [100]) * 24_000).tobytes())

    try:
        _synthesize_timed_beats(
            AudibleTTS(),
            version,
            two_units,
            budget=TTSRequestBudget(maximum=1),
        )
    except NarrationError as error:
        assert "visible limit of 1" in str(error)
    else:
        raise AssertionError("A speech-work request beyond the explicit budget was made.")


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


def test_word_sequence_without_validated_alignment_falls_back_to_one_measured_phrase(tmp_path: Path) -> None:
    output = tmp_path / "fallback.ass"
    write_timed_narration_captions(
        [
            TimedNarrationCaption(
                start=2.0,
                end=5.0,
                text="Review each result",
                emphasized_text="Review",
                placement=CaptionPlacement.TOP,
                mode=CaptionMode.WORD_SEQUENCE,
                spoken_text="Review each result on screen",
                spoken_words=(),
            )
        ],
        output,
    )

    content = output.read_text(encoding="utf-8")
    assert content.count("Dialogue:") == 1
    assert "0:00:02.00,0:00:05.00" in content
    assert "Review" in content and "each result" in content


def test_generated_word_alignment_requires_exact_ordered_script_match(settings) -> None:
    store = ProjectStore(settings)
    plan = NarrationPlan(
        schema_version=3,
        script="Review the visible result",
        delivery_instruction="Speak this short line clearly at a natural conversational pace.",
        voice=NarrationVoice.KORE,
        rationale="The line describes only the exact visible result shown in the clip.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=10,
                end=15,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=[
            NarrationBeat(
                source_start=10,
                source_end=15,
                spoken_text="Review the visible result",
                caption_text="Review the visible result",
                emphasized_text="Review",
                placement=CaptionPlacement.TOP,
                caption_mode=CaptionMode.WORD_SEQUENCE,
                scheduled_start_seconds=0,
                scheduled_end_seconds=2,
            )
        ],
    )
    exact_words = [
        TranscriptWord(text=text, start=index * 0.4, end=index * 0.4 + 0.3)
        for index, text in enumerate(["Review", "the", "visible", "result"])
    ]

    class AlignmentTranscriber:
        def __init__(self, words):
            self.words = words

        def transcribe(self, _audio_path, _model_name):
            return SimpleNamespace(segments=[SimpleNamespace(words=self.words)])

    exact_service = NarrationService(
        store,
        settings,
        narration_transcriber=AlignmentTranscriber(exact_words),
    )
    words, status = exact_service._generated_narration_words(Path("unused.wav"), plan)
    assert words == exact_words
    assert status is NarrationAlignmentStatus.AVAILABLE_VALIDATED

    mismatch_service = NarrationService(
        store,
        settings,
        narration_transcriber=AlignmentTranscriber(
            [*exact_words[:-1], TranscriptWord(text="screen", start=1.2, end=1.5)]
        ),
    )
    words, status = mismatch_service._generated_narration_words(Path("unused.wav"), plan)
    assert words == []
    assert status is NarrationAlignmentStatus.UNAVAILABLE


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
            return TTSResult(pcm=(array("h", [100]) * int(24_000 * 9.2)).tobytes())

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
            return SimpleNamespace(
                output_text=_candidate_relative_plan().model_dump_json(),
                usage=None,
                steps=[],
            )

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
    assert "schema_version" in options["response_format"]["schema"]["required"]
    assert "timebase" in options["response_format"]["schema"]["required"]
    assert options["response_format"]["schema"]["properties"]["timebase"]["enum"] == [
        "candidate_relative"
    ]
    assert "beats" in options["response_format"]["schema"]["required"]
    beat_schema = options["response_format"]["schema"]["properties"]["beats"]["items"]
    assert "section_ids" in beat_schema["required"] and "visible_action" in beat_schema["required"]
    assert "kind" in beat_schema["required"] and "silence_reason" in beat_schema["required"]
    assert "beats" in narration_plan_response_schema()["required"]


def test_gemini_director_pages_complete_long_manifest_before_local_aggregation(tmp_path: Path) -> None:
    sections = []
    frame_paths = []
    for index in range(1, 18):
        start = float((index - 1) * 8)
        end = float(index * 8)
        sections.append(
            SourceFrameSection(
                id=f"section-{index:02d}",
                source_start=start,
                source_end=end,
                candidate_start=start,
                candidate_end=end,
                sample_source_time=start + 0.5,
                source_frame_path=f"editorial/frames/clip-01-v1/source-section-{index:02d}.jpg",
                selection_reason=(
                    FrameSectionReason.OPENING
                    if index == 1
                    else FrameSectionReason.CLOSING
                    if index == 17
                    else FrameSectionReason.COVERAGE_SAMPLE
                ),
            )
        )
        path = tmp_path / f"section-{index:02d}.jpg"
        path.write_bytes(f"image-{index}".encode())
        frame_paths.append(path)
    manifest = SourceFrameManifest(
        schema_version=2,
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=0,
        source_end=136,
        sections=sections,
    )
    windows = manifest_windows(manifest)
    calls: list[dict[str, object]] = []

    class FakeInteractions:
        def create(self, **options):
            calls.append(options)
            schema = options["response_format"]["schema"]
            if "visible_sequence_summary" in schema["properties"]:
                window = windows[len(calls) - 1]
                payload = {
                    "schema_version": 1,
                    "source_sha256": manifest.source_sha256,
                    "version_id": manifest.version_id,
                    "window_id": window.id,
                    "window_index": window.index,
                    "window_count": window.count,
                    "section_ids": list(window.section_ids),
                    "visible_sequence_summary": f"Visible ordered actions for {window.id}.",
                }
                return SimpleNamespace(output_text=json.dumps(payload), usage_metadata=None)
            return SimpleNamespace(
                id="aggregate-plan",
                output_text=_candidate_relative_plan().model_dump_json(),
                usage_metadata=None,
                steps=[],
            )

    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: SimpleNamespace(interactions=FakeInteractions()),
    )

    result = director.plan(manifest, frame_paths, "Build the complete plan.", use_current_research=False)

    assert result.plan.timebase is NarrationTimebase.CANDIDATE_RELATIVE
    assert len(calls) == len(windows) + 1
    assert [[part["type"] for part in call["input"]] for call in calls[:-1]] == [
        ["text", *(["image"] * len(window.sections))]
        for window in windows
    ]
    assert calls[-1]["input"][0]["type"] == "text"
    assert "section-17" in calls[-1]["input"][0]["text"]
    assert all(len(call["input"]) - 1 <= 8 for call in calls[:-1])


def test_gemini_director_can_self_correct_without_remote_interaction_state() -> None:
    captured: dict[str, object] = {}

    class FakeInteractions:
        def create(self, **options):
            captured["options"] = options
            payload = {
                "failure_explanation": "The prior first beat exceeded its allowed spoken-word range for the visible duration.",
                "reusable_prompt_instruction": "Limit every beat to the required spoken-word range before proposing captions.",
                "plan": _candidate_relative_plan().model_dump(mode="json"),
            }
            return SimpleNamespace(id="second-turn", output_text=json.dumps(payload), usage=None)

    client = SimpleNamespace(interactions=FakeInteractions())
    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: client,
    )

    result = director.correct("", "The local gate rejected your first beat. Correct it.")

    options = captured["options"]
    assert "previous_interaction_id" not in options
    assert options["input"] == [{"type": "text", "text": "The local gate rejected your first beat. Correct it."}]
    assert options["generation_config"] == {"thinking_level": "high"}
    assert result.interaction_id == "second-turn"
    assert "spoken-word range" in result.failure_explanation
    assert result.plan.script == _plan().script


def test_gemini_director_correction_attaches_and_deletes_bounded_video(tmp_path: Path) -> None:
    proxy = tmp_path / "failed-plan-context.mp4"
    proxy.write_bytes(b"video")
    deleted: list[str] = []
    captured: dict[str, object] = {}
    request = NarrationVideoWindowRequest(
        window=ContextWindow(
            id="context-window-0001-of-0001",
            index=1,
            count=1,
            kind="narration",
            source_start=10,
            source_end=50,
        ),
        proxy_path=proxy,
        source_sha256="a" * 64,
        version_id="clip-01-v1",
        candidate_source_start=10,
    )

    class Files:
        def upload(self, *, file):
            assert file == proxy
            return SimpleNamespace(
                name="files/correction-context",
                uri="gemini://correction-context",
                mime_type="video/mp4",
                state="ACTIVE",
            )

        def delete(self, *, name):
            deleted.append(name)

    class Interactions:
        def create(self, **options):
            captured["options"] = options
            payload = {
                "failure_explanation": "The rejected caption paraphrased the spoken phrase instead of copying it exactly.",
                "reusable_prompt_instruction": "Copy every phrase caption verbatim from the matching spoken text.",
                "plan": _candidate_relative_plan().model_dump(mode="json"),
            }
            return SimpleNamespace(id="resolution-turn", output_text=json.dumps(payload), usage=None)

    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
    )
    result = director.correct("", "Resolve the exact saved failure.", (request,))

    options = captured["options"]
    assert [part["type"] for part in options["input"]] == ["video", "text"]
    assert options["input"][0]["uri"] == "gemini://correction-context"
    assert options["input"][1]["text"] == "Resolve the exact saved failure."
    assert deleted == ["files/correction-context"]
    assert result.interaction_id == "resolution-turn"


def test_gemini_director_plans_and_verifies_against_the_actual_bounded_video(tmp_path: Path) -> None:
    proxy = tmp_path / "bounded.mp4"
    proxy.write_bytes(b"video")
    deleted: list[str] = []
    calls: list[dict[str, object]] = []
    request = NarrationVideoWindowRequest(
        window=ContextWindow(
            id="context-window-0001-of-0001",
            index=1,
            count=1,
            kind="narration",
            source_start=10,
            source_end=50,
        ),
        proxy_path=proxy,
        source_sha256="a" * 64,
        version_id="clip-01-v1",
        candidate_source_start=10,
    )

    class Files:
        def upload(self, *, file):
            assert file == proxy
            return SimpleNamespace(
                name="files/bounded",
                uri="gemini://bounded",
                mime_type="video/mp4",
                state="ACTIVE",
            )

        def delete(self, *, name):
            deleted.append(name)

    class Interactions:
        def create(self, **options):
            calls.append(options)
            if len(calls) == 1:
                return SimpleNamespace(
                    id="plan-turn",
                    output_text=_candidate_relative_plan().model_dump_json(),
                    usage_metadata=None,
                    steps=[],
                )
            indexes = [
                index
                for index, beat in enumerate(_candidate_relative_plan().beats)
                if beat.kind is NarrationSegmentKind.SPEECH
            ]
            payload = {
                "schema_version": 1,
                "source_sha256": "a" * 64,
                "version_id": "clip-01-v1",
                "window_id": request.window.id,
                "window_index": 1,
                "window_count": 1,
                "verdicts": [
                    {
                        "beat_index": index,
                        "supported": True,
                        "evidence": "The proposed action and timing are directly visible.",
                        "issue": "",
                    }
                    for index in indexes
                ],
            }
            return SimpleNamespace(output_text=json.dumps(payload), usage_metadata=None)

    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: SimpleNamespace(files=Files(), interactions=Interactions()),
    )
    result = director.plan(
        SourceFrameManifest(
            version_id="clip-01-v1",
            source_sha256="a" * 64,
            source_start=10,
            source_end=50,
            sections=[
                SourceFrameSection(
                    id="section-01",
                    source_start=10,
                    source_end=50,
                    candidate_start=0,
                    candidate_end=40,
                    sample_source_time=10.5,
                    source_frame_path="editorial/frames/clip-01-v1/source-section-01.jpg",
                    selection_reason=FrameSectionReason.OPENING,
                )
            ],
        ),
        [],
        "Plan only directly visible facts.",
        False,
        (request,),
    )

    assert result.grounding_failures == ()
    assert len(result.grounding_audit) == 1
    assert [[part["type"] for part in call["input"]] for call in calls] == [
        ["video", "text"],
        ["video", "text"],
    ]
    assert calls[0]["input"][0]["resolution"] == "high"
    assert "Do not approve a claim merely because it sounds plausible" in calls[1]["input"][1]["text"]
    assert deleted == ["files/bounded"]


def test_measured_speech_tail_becomes_the_following_explicit_silence() -> None:
    version = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=2,
        source_end=12,
        decision_summary="Measured schedule fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    speech = NarrationBeat(
        source_start=2,
        source_end=8,
        kind=NarrationSegmentKind.SPEECH,
        spoken_text="A directly visible action.",
        silence_reason="",
        caption_text="A directly visible action",
        emphasized_text="visible",
        placement=CaptionPlacement.BOTTOM,
        scheduled_start_seconds=0,
        scheduled_end_seconds=4,
    )
    silence = NarrationBeat(
        source_start=8,
        source_end=12,
        kind=NarrationSegmentKind.INTENTIONAL_SILENCE,
        spoken_text="",
        silence_reason="The visible result needs quiet inspection.",
        caption_text="",
        emphasized_text="",
        placement=CaptionPlacement.BOTTOM,
        caption_mode=CaptionMode.NONE,
        scheduled_start_seconds=6,
        scheduled_end_seconds=10,
    )
    plan = NarrationPlan(
        schema_version=3,
        timebase=NarrationTimebase.SOURCE_ABSOLUTE,
        script=speech.spoken_text,
        delivery_instruction="Use a clear and natural delivery.",
        voice=NarrationVoice.KORE,
        rationale="The speech and explicit quiet follow the visible evidence.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=2,
                end=8,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=[speech, silence],
    )

    reconciled = _reconcile_measured_speech_tails(plan, version)

    assert reconciled.beats[0].source_end == 6
    assert reconciled.beats[1].source_start == 6
    assert reconciled.beats[1].scheduled_start_seconds == 4
    assert [(item.start, item.end) for item in reconciled.evidence] == [(2, 6), (6, 12)]


def test_measured_speech_tail_creates_explicit_visible_quiet() -> None:
    version = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=2,
        source_end=12,
        decision_summary="Measured-tail fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    speech = NarrationBeat(
        source_start=2,
        source_end=12,
        kind=NarrationSegmentKind.SPEECH,
        spoken_text="A directly visible action.",
        silence_reason="",
        caption_text="A directly visible action",
        emphasized_text="visible",
        placement=CaptionPlacement.BOTTOM,
        scheduled_start_seconds=0,
        scheduled_end_seconds=4,
        actual_audio_duration_seconds=4,
        pcm_duration_seconds=4,
        audible_start_seconds=0,
        audible_end_seconds=4,
        section_ids=["section-01"],
        visible_action="A source-supported action remains visible.",
    )
    plan = NarrationPlan(
        schema_version=3,
        timebase=NarrationTimebase.SOURCE_ABSOLUTE,
        script=speech.spoken_text,
        delivery_instruction="Use a clear and natural delivery.",
        voice=NarrationVoice.KORE,
        rationale="The spoken line explains the visible action.",
        evidence=[
            RevisionEvidence(
                kind=RevisionEvidenceKind.VISUAL,
                start=2,
                end=12,
                supports=RevisionEvidenceSupport.NARRATION,
            )
        ],
        beats=[speech],
    )

    reconciled = _reconcile_measured_speech_tails(plan, version)

    assert [(beat.kind, beat.source_start, beat.source_end) for beat in reconciled.beats] == [
        (NarrationSegmentKind.SPEECH, 2, 6),
        (NarrationSegmentKind.INTENTIONAL_SILENCE, 6, 12),
    ]
    quiet = reconciled.beats[1]
    assert quiet.scheduled_start_seconds == 4
    assert quiet.scheduled_end_seconds == 10
    assert quiet.section_ids == ["section-01"]
    assert quiet.visible_action == "A source-supported action remains visible."
    assert quiet.caption_mode is CaptionMode.NONE
    assert [(item.start, item.end) for item in reconciled.evidence] == [(2, 6), (6, 12)]


def test_candidate_relative_timebase_maps_nonzero_source_without_numeric_guessing() -> None:
    from resono_clipper.models import RevisionArtifacts, RevisionVersion

    revision = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=2,
        source_end=52,
        decision_summary="Offset source fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )
    plan = _candidate_relative_plan()
    first = plan.beats[0].model_copy(update={"source_start": 1, "source_end": 12})
    canonical = _canonicalize_timed_evidence(
        plan.model_copy(update={"beats": [first, *plan.beats[1:]]}),
        revision,
    )

    assert canonical.timebase is NarrationTimebase.SOURCE_ABSOLUTE
    assert canonical.beats[0].source_start == 3
    assert canonical.beats[0].source_end == 14

    legacy_payload = _plan().model_dump(mode="json")
    legacy_payload.pop("schema_version")
    legacy_payload.pop("timebase")
    legacy = NarrationPlan.model_validate(legacy_payload)
    legacy_canonical = _canonicalize_timed_evidence(legacy, revision)
    assert legacy.timebase is NarrationTimebase.SOURCE_ABSOLUTE
    assert legacy_canonical.beats[0].source_start == 10
    assert legacy_canonical.beats[0].source_end == 20


def test_long_narration_transcript_evidence_is_bounded_and_spans_the_complete_clip() -> None:
    words = [
        TranscriptWord(text=f"word-{index}", start=index * 0.5, end=index * 0.5 + 0.4)
        for index in range(1_000)
    ]

    lines, compacted = _bounded_narration_transcript_lines(words)

    assert compacted is True
    assert len(lines) <= 240
    assert "word-0" in lines[0]
    assert "word-999" in lines[-1]


def test_timing_gate_exposes_sanitized_pcm_and_schedule_measurements() -> None:
    from resono_clipper.models import RevisionArtifacts, RevisionVersion

    revision = RevisionVersion(
        id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=50,
        decision_summary="Measured failure fixture.",
        artifacts=RevisionArtifacts(preview_path="previews/clip-01.mp4"),
    )

    class OverflowTTS:
        def synthesize(self, _script, _delivery, _voice):
            pcm = array("h", [0] * (24_000 * 12))
            pcm[24_000] = 100
            pcm[24_000 * 11] = -100
            return TTSResult(pcm=pcm.tobytes())

    try:
        _synthesize_timed_beats(OverflowTTS(), revision, _plan())
    except NarrationError as error:
        measurements = getattr(error, "measurements", [])
        assert len(measurements) == 1
        assert measurements[0]["pcm_duration_seconds"] == 12.0
        assert measurements[0]["audible_start_seconds"] == 1.0
        assert measurements[0]["audible_end_seconds"] > 11.0
        assert measurements[0]["scheduled_start_seconds"] == 0.0
        assert measurements[0]["scheduled_end_seconds"] == 12.0
    else:
        raise AssertionError("An overflowing narration segment was accepted.")


def test_new_provider_plan_rejects_missing_or_unknown_timebase(tmp_path: Path) -> None:
    image = tmp_path / "source.jpg"
    image.write_bytes(b"image")
    manifest = SourceFrameManifest(
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=50,
        sections=[
            SourceFrameSection(
                id="section-01",
                source_start=10,
                source_end=30,
                candidate_start=0,
                candidate_end=20,
                sample_source_time=10.5,
                source_frame_path="editorial/frames/clip-01-v1/source-section-01.jpg",
                selection_reason=FrameSectionReason.OPENING,
            ),
            SourceFrameSection(
                id="section-02",
                source_start=30,
                source_end=50,
                candidate_start=20,
                candidate_end=40,
                sample_source_time=49.5,
                source_frame_path="editorial/frames/clip-01-v1/source-section-02.jpg",
                selection_reason=FrameSectionReason.CLOSING,
            ),
        ],
    )
    missing = _candidate_relative_plan().model_dump(mode="json")
    missing.pop("timebase")
    client = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **_options: SimpleNamespace(
                output_text=json.dumps(missing),
                usage=None,
                steps=[],
            )
        )
    )
    director = GeminiFileNarrationDirector(
        "test-key",
        "gemini-director-test",
        client_factory=lambda **_kwargs: client,
    )

    try:
        director.plan(manifest, [image, image], "Use the visible source.", False)
    except NarrationError as error:
        assert "candidate-relative timebase" in str(error)
    else:
        raise AssertionError("A new provider plan without a timebase was accepted.")

    unknown = _candidate_relative_plan().model_dump(mode="json")
    unknown["timebase"] = "sometimes_relative"
    try:
        NarrationPlan.model_validate(unknown)
    except ValidationError:
        pass
    else:
        raise AssertionError("An unknown narration timebase was accepted.")


def test_timing_measurements_are_persisted_in_correction_record(tmp_path: Path) -> None:
    path = tmp_path / "correction.json"
    measurement = {
        "source_start": 10.0,
        "source_end": 20.0,
        "pcm_duration_seconds": 12.0,
        "audible_start_seconds": 1.0,
        "audible_end_seconds": 11.001,
        "scheduled_start_seconds": 0.0,
        "scheduled_end_seconds": 12.0,
        "alignment_status": "not_attempted",
    }
    _write_narration_correction_record(
        path,
        "narration-1",
        "Create a bounded source-grounded narration.",
        [
            {
                "plan_attempt": 1,
                "local_gate_failure": "Generated audio overflowed its visible interval.",
                "rejected_plan": _plan().model_dump(mode="json"),
                "timing_measurements": [measurement],
            }
        ],
        outcome="awaiting_gemini_self_correction",
    )

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 2
    assert saved["attempts"][0]["timing_measurements"] == [measurement]


def test_failed_resolution_restores_the_latest_complete_plan_and_audit(tmp_path: Path) -> None:
    path = tmp_path / "clip-01-v1-narration-1.json"
    rejected = _candidate_relative_plan()
    revised = rejected.model_copy(update={"rationale": "The complete revised plan preserves valid choices."})
    attempts = [
        {
            "plan_attempt": 1,
            "local_gate_failure": "The first plan failed the exact caption gate.",
            "rejected_plan": rejected.model_dump(mode="json"),
            "revised_plan": revised.model_dump(mode="json"),
        }
    ]
    _write_narration_correction_record(
        path,
        "narration-1",
        "Complete saved brief and direction.",
        attempts,
        outcome="correction_limit_reached",
        grounding_audit=[{"window_id": "context-window-0001-of-0001"}],
    )

    result, restored_attempts, grounding, initial_prompt = _load_failed_narration_resolution(
        path,
        "narration-1",
    )

    assert result.plan.rationale == revised.rationale
    assert restored_attempts == attempts
    assert grounding == [{"window_id": "context-window-0001-of-0001"}]
    assert initial_prompt == "Complete saved brief and direction."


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
