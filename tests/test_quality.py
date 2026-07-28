from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from resono_clipper.models import (
    FrameSectionReason,
    QualityGrade,
    QualityReview,
    QualityRubric,
    SourceFrameManifest,
    SourceFrameSection,
)
from resono_clipper.quality import GeminiImageQualityCritic, QualityService, quality_review_response_schema


def _manifest() -> SourceFrameManifest:
    return SourceFrameManifest(
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=10,
        source_end=30,
        sections=[
            SourceFrameSection(
                id="section-01",
                source_start=10,
                source_end=20,
                candidate_start=0,
                candidate_end=10,
                sample_source_time=10.5,
                source_frame_path="editorial/frames/clip-01-v1/source-section-01.jpg",
                selection_reason=FrameSectionReason.OPENING,
                visible_action="The item review list opens.",
            ),
            SourceFrameSection(
                id="section-02",
                source_start=20,
                source_end=30,
                candidate_start=10,
                candidate_end=20,
                sample_source_time=29.5,
                source_frame_path="editorial/frames/clip-01-v1/source-section-02.jpg",
                selection_reason=FrameSectionReason.CLOSING,
                visible_action="The item detail screen closes the workflow.",
            ),
        ],
    )


def _a_review() -> QualityReview:
    return QualityReview(
        grade=QualityGrade.A,
        ready_for_human_approval=True,
        rubric=QualityRubric(
            visual_voice_correspondence=4,
            audio_flow=5,
            caption_legibility=4,
            source_integrity=5,
            hook_structure=4,
            social_polish=4,
        ),
        summary="The screenshots show a readable, source-matched social treatment.",
        reusable_prompt_instruction="Keep captions inside the lower safe zone and tied to each visible screen change.",
    )


def test_image_quality_critic_uses_inline_frames_not_video(tmp_path: Path) -> None:
    captured: dict[str, object] = {}

    class FakeInteractions:
        def create(self, **options):
            captured["options"] = options
            return SimpleNamespace(output_text=_a_review().model_dump_json())

    image = tmp_path / "render.jpg"
    image.write_bytes(b"image")
    critic = GeminiImageQualityCritic(
        "test-key",
        "gemini-quality-test",
        client_factory=lambda **_kwargs: SimpleNamespace(interactions=FakeInteractions()),
    )

    result = critic.review(_manifest(), [image, image], "Review these rendered screenshots.")

    options = captured["options"]
    assert result.review.grade is QualityGrade.A
    assert options["generation_config"] == {"thinking_level": "high"}
    assert options["response_format"]["schema"] == quality_review_response_schema()
    assert [part["type"] for part in options["input"]] == ["text", "image", "image"]
    assert all(part["type"] != "video" for part in options["input"])


def test_image_quality_critic_reviews_complete_long_manifest_in_bounded_windows(tmp_path: Path) -> None:
    calls: list[dict[str, object]] = []

    class FakeInteractions:
        def create(self, **options):
            calls.append(options)
            return SimpleNamespace(output_text=_a_review().model_dump_json(), usage_metadata=None)

    sections = []
    paths = []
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
        path = tmp_path / f"render-{index:02d}.jpg"
        path.write_bytes(b"rendered image")
        paths.append(path)
    manifest = SourceFrameManifest(
        schema_version=2,
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=0,
        source_end=136,
        sections=sections,
    )
    critic = GeminiImageQualityCritic(
        "test-key",
        "gemini-quality-test",
        client_factory=lambda **_kwargs: SimpleNamespace(interactions=FakeInteractions()),
    )

    result = critic.review(manifest, paths, "Review the complete rendered output.")

    assert result.review.grade is QualityGrade.A
    assert result.review.ready_for_human_approval is True
    assert len(calls) == 3
    assert [len(call["input"]) - 1 for call in calls] == [8, 8, 3]
    assert "section-17" in calls[-1]["input"][0]["text"]


def test_quality_review_rejects_a_false_ready_grade() -> None:
    try:
        QualityReview(
            grade=QualityGrade.A,
            ready_for_human_approval=True,
            rubric=QualityRubric(
                visual_voice_correspondence=3,
                audio_flow=5,
                caption_legibility=5,
                source_integrity=5,
                hook_structure=5,
                social_polish=5,
            ),
            summary="The edit still has a visible caption problem.",
            reusable_prompt_instruction="Keep captions inside safe margins.",
        )
    except ValueError as error:
        assert "approval-ready" in str(error)
    else:
        raise AssertionError("A weak A review was accepted.")


def test_visual_review_stops_after_one_critique_without_creating_a_draft() -> None:
    """The review button is observation-only: no retry or narration service exists here."""

    service = object.__new__(QualityService)
    project = SimpleNamespace(id="project-01")
    history = SimpleNamespace(candidate_id="clip-01")
    version = SimpleNamespace(id="clip-01-v1")
    draft = SimpleNamespace(id="narration-1")
    calls: list[object] = []

    service._inputs = lambda *_args: (project, history, version, draft)
    service._review_attempt = lambda *_args, attempt: calls.append(("review", attempt)) or _a_review()
    service._persist_review = lambda *_args: calls.append(("persist",))
    service._finish = lambda _project_id, message: calls.append(("finish", message)) or "finished"

    assert service.run_started("project-01", "clip-01", "narration-1") == "finished"
    assert calls == [("review", 1), ("persist",), ("finish", None)]
    assert not hasattr(service, "_narration")
