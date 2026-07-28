"""One-shot image-only Gemini visual reviews for existing narration drafts."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import logging
from pathlib import Path
import subprocess
from typing import Callable, Protocol

from pydantic import ValidationError

from .config import Settings
from .editorial import EditorialLedgerService
from .frame_manifest import FrameManifestError, ManifestWindow, extract_video_frame, manifest_windows
from .models import (
    CandidateRevisionHistory,
    EditorialProjectStatus,
    NarrationDraft,
    ProviderUsage,
    ProjectState,
    ProjectStatus,
    QualityGrade,
    QualityReview,
    QualityRubric,
    RevisionVersion,
    SourceFrameManifest,
    Stage,
)
from .projects import ProjectNotFoundError, ProjectStateError, ProjectStore, write_json_atomic
from .revise import _gemini_api_key, _provider_usage


FRAME_TIMEOUT_SECONDS = 90


logger = logging.getLogger(__name__)

Runner = Callable[..., subprocess.CompletedProcess[str]]


class QualityError(RuntimeError):
    """A safe visual-review failure that preserves the existing draft."""


@dataclass(frozen=True)
class QualityResult:
    review: QualityReview
    usage: ProviderUsage | None = None


class GeminiQualityCritic(Protocol):
    def review(
        self,
        manifest: SourceFrameManifest,
        render_frame_paths: list[Path],
        prompt: str,
    ) -> QualityResult:
        """Return a strict visual critique from real local rendered-frame images."""


class GeminiImageQualityCritic:
    """Inline-image Interactions adapter; it never uploads the video file."""

    def __init__(self, api_key: str, model_name: str, client_factory: Callable[..., object] | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client_factory = client_factory

    def review(self, manifest: SourceFrameManifest, render_frame_paths: list[Path], prompt: str) -> QualityResult:
        if len(render_frame_paths) != len(manifest.sections):
            raise QualityError("The rendered screenshot set is incomplete. Nothing was changed.")
        try:
            windows = manifest_windows(manifest)
            path_by_section = {
                section.id: path
                for section, path in zip(manifest.sections, render_frame_paths, strict=True)
            }
            # Keep the root client alive for the entire request. Accessing its
            # sub-client inline can let the root be finalized and close httpx
            # before the interaction is sent.
            client = self._create_client()
            reviews: list[QualityReview] = []
            usages: list[ProviderUsage] = []
            for window in windows:
                inputs: list[dict[str, str]] = [
                    {"type": "text", "text": prompt + "\n\n" + _quality_window_prompt(window)}
                ]
                for section in window.sections:
                    data = path_by_section[section.id].read_bytes()
                    if not data:
                        raise QualityError("A rendered screenshot is unavailable. Nothing was changed.")
                    inputs.append(
                        {
                            "type": "image",
                            "data": base64.b64encode(data).decode("ascii"),
                            "mime_type": "image/jpeg",
                        }
                    )
                interaction = client.interactions.create(
                    model=self._model_name,
                    input=inputs,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": quality_review_response_schema(),
                    },
                    generation_config={"thinking_level": "high"},
                )
                raw_text = getattr(interaction, "output_text", None)
                if not isinstance(raw_text, str) or not raw_text.strip():
                    raise QualityError("Gemini did not return a usable visual quality review. Nothing was changed.")
                review = QualityReview.model_validate_json(raw_text)
                _validate_window_review(window, review)
                reviews.append(review)
                if (usage := _provider_usage(interaction)) is not None:
                    usages.append(usage)
            return QualityResult(
                review=_aggregate_window_reviews(reviews),
                usage=_sum_quality_usage(usages),
            )
        except QualityError:
            raise
        except ValidationError as error:
            raise QualityError("Gemini returned an invalid visual quality review. Nothing was changed.") from error
        except OSError as error:
            raise QualityError("A rendered screenshot could not be read. Nothing was changed.") from error
        except Exception as error:
            logger.exception("Image-only Gemini quality review failed")
            raise QualityError("Gemini could not complete the image quality review. Nothing was changed.") from error

    def _create_client(self) -> object:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise QualityError("The Gemini client package is unavailable. Re-run run.sh and try again.") from error
            factory = genai.Client
        try:
            return factory(api_key=self._api_key)
        except Exception as error:
            raise QualityError("Gemini could not be prepared for visual quality review. Try again.") from error


def quality_review_response_schema() -> dict[str, object]:
    """Return a compact Gemini wire contract; Pydantic validates the result.

    Keep nullable/defaulted persistence fields out of the provider schema. This
    is intentionally equivalent to the creative-review fields Gemini can
    determine from images, while the local service supplies attempt number,
    rendered-frame paths, usage, and timestamp after the response returns.
    """

    criterion_values = [
        "visual_voice_correspondence",
        "audio_flow",
        "caption_legibility",
        "source_integrity",
        "hook_structure",
        "social_polish",
    ]
    finding_schema: dict[str, object] = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "section_ids": {"type": "array", "items": {"type": "string"}},
            "candidate_start": {"type": "number"},
            "candidate_end": {"type": "number"},
            "criterion": {"type": "string", "enum": criterion_values},
            "blocking": {"type": "boolean"},
            "failure": {"type": "string"},
            "viewer_impact": {"type": "string"},
            "correction_instruction": {"type": "string"},
        },
        "required": [
            "section_ids",
            "candidate_start",
            "candidate_end",
            "criterion",
            "blocking",
            "failure",
            "viewer_impact",
            "correction_instruction",
        ],
    }
    rubric_properties = {
        "visual_voice_correspondence": {"type": "integer"},
        "audio_flow": {"type": "integer"},
        "caption_legibility": {"type": "integer"},
        "source_integrity": {"type": "integer"},
        "hook_structure": {"type": "integer"},
        "social_polish": {"type": "integer"},
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "grade": {"type": "string", "enum": ["A", "B", "C", "D", "F"]},
            "ready_for_human_approval": {"type": "boolean"},
            "rubric": {
                "type": "object",
                "additionalProperties": False,
                "properties": rubric_properties,
                "required": list(rubric_properties),
            },
            "summary": {"type": "string"},
            "findings": {"type": "array", "items": finding_schema},
            "reusable_prompt_instruction": {"type": "string"},
        },
        "required": [
            "grade",
            "ready_for_human_approval",
            "rubric",
            "summary",
            "findings",
            "reusable_prompt_instruction",
        ],
    }


class QualityService:
    """One explicit screenshot critique that cannot create or alter a draft."""

    def __init__(
        self,
        store: ProjectStore,
        settings: Settings,
        ledger_service: EditorialLedgerService | None = None,
        critic_factory: Callable[[str, str], GeminiQualityCritic] | None = None,
        runner: Runner = subprocess.run,
    ) -> None:
        self._store = store
        self._settings = settings
        self._ledger = ledger_service or EditorialLedgerService(store)
        self._critic_factory = critic_factory or _default_critic
        self._runner = runner

    def begin(self, project_id: str, candidate_id: str, draft_id: str) -> tuple[ProjectState, bool]:
        project, _history, _version, draft = self._inputs(project_id, candidate_id, draft_id)
        if project.status in {ProjectStatus.ANALYZING, ProjectStatus.RENDERING}:
            raise QualityError("Another local video operation is already running. Wait for it to finish.")
        if draft.artifacts.output_path:
            raise QualityError("This draft is already a finished video. Start quality review from a review draft instead.")
        if draft.quality_reviews:
            raise QualityError("This draft has already had its one visual review. It was not changed.")
        project.status = ProjectStatus.ANALYZING
        project.active_stage = Stage.QUALITY
        project.error = None
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.NARRATING
        self._store.save(project)
        return project, True

    def run_started(self, project_id: str, candidate_id: str, draft_id: str) -> ProjectState:
        """Critique one screenshot set, persist the result, and always stop."""

        try:
            project, history, version, draft = self._inputs(project_id, candidate_id, draft_id)
            review = self._review_attempt(project, history, version, draft, attempt=1)
            self._persist_review(project.id, history.candidate_id, version.id, draft.id, review)
            return self._finish(project_id, None)
        except (QualityError, FrameManifestError, ProjectNotFoundError, ProjectStateError) as error:
            return self._finish(project_id, str(error))

    def _review_attempt(
        self,
        project: ProjectState,
        history: CandidateRevisionHistory,
        version: RevisionVersion,
        draft: NarrationDraft,
        attempt: int,
    ) -> QualityReview:
        if not draft.artifacts.frame_manifest_path:
            raise QualityError("This voice draft has no saved source-frame map. Create a new timed draft before visual quality review.")
        project_dir = self._store.project_dir(project.id)
        manifest_path = project_dir / draft.artifacts.frame_manifest_path
        try:
            manifest = SourceFrameManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as error:
            raise QualityError("The saved source-frame map is unavailable. Create a new timed draft before visual quality review.") from error
        if manifest.version_id != version.id or manifest.source_sha256 != version.source_sha256:
            raise QualityError("The saved source-frame map does not match this draft. Nothing was changed.")
        preview_path = project_dir / draft.artifacts.preview_path
        if not preview_path.is_file():
            raise QualityError("The narrated preview is unavailable. Create a new draft before visual quality review.")
        attempt_dir = project_dir / "editorial" / "quality" / version.id / draft.id / f"attempt-{attempt}"
        render_paths: list[Path] = []
        relative_paths: list[str] = []
        for section in manifest.sections:
            output = attempt_dir / f"render-{section.id}.jpg"
            extract_video_frame(preview_path, section.sample_source_time - version.source_start, output, runner=self._runner)
            render_paths.append(output)
            relative_paths.append(str(output.relative_to(project_dir)))
        prompt = build_quality_prompt(project, version, draft, manifest)
        critic = self._critic_factory(_gemini_api_key(), self._settings.gemini_director_model)
        result = critic.review(manifest, render_paths, prompt)
        review = result.review.model_copy(
            update={"attempt": attempt, "rendered_frame_paths": relative_paths, "usage": result.usage}
        )
        _validate_review_evidence(review, manifest, version)
        write_json_atomic(attempt_dir / "review.json", review.model_dump(mode="json"))
        return review

    def _persist_review(
        self,
        project_id: str,
        candidate_id: str,
        version_id: str,
        draft_id: str,
        review: QualityReview,
    ) -> None:
        ledger = self._ledger.load_ledger(project_id)
        history = next((item for item in ledger.histories if item.candidate_id == candidate_id), None)
        if history is None:
            raise QualityError("The saved editorial record is unavailable. Nothing was changed.")
        version = next((item for item in history.versions if item.id == version_id), None)
        if version is None:
            raise QualityError("The saved editorial version is unavailable. Nothing was changed.")
        draft = next((item for item in version.narration_drafts if item.id == draft_id), None)
        if draft is None:
            raise QualityError("The saved voice draft is unavailable. Nothing was changed.")
        draft.quality_reviews.append(review)
        self._ledger.save_ledger(project_id, ledger)

    def _inputs(self, project_id: str, candidate_id: str, draft_id: str) -> tuple[ProjectState, CandidateRevisionHistory, RevisionVersion, NarrationDraft]:
        project = self._store.load(project_id)
        history = self._ledger.load_history(project_id, candidate_id)
        if history is None:
            raise QualityError("Continue to Phase 2 with this clip before visual quality review.")
        for version in reversed(history.versions):
            for draft in version.narration_drafts:
                if draft.id == draft_id:
                    return project, history, version, draft
        raise QualityError("That voice draft is no longer available.")

    def _finish(self, project_id: str, message: str | None) -> ProjectState:
        project = self._store.load(project_id)
        project.status = ProjectStatus.REVIEW
        project.active_stage = None
        project.error = message
        if project.editorial is not None:
            project.editorial.status = EditorialProjectStatus.REVIEWING
        self._store.save(project)
        return project


def build_quality_prompt(
    project: ProjectState,
    version: RevisionVersion,
    draft: NarrationDraft,
    manifest: SourceFrameManifest,
) -> str:
    """Strictly limit Gemini to quality observations it can make from screenshots."""

    local_timing = [
        {
            "section_ids": beat.section_ids,
            "candidate_start": round(beat.source_start - version.source_start, 3),
            "candidate_end": round(beat.source_start - version.source_start + (beat.actual_audio_duration_seconds or 0), 3),
            "visible_action": beat.visible_action,
            "caption": beat.caption_text,
            "caption_mode": beat.caption_mode.value,
        }
        for beat in draft.plan.beats
    ]
    return "\n".join(
        [
            "You are an exacting purpose-built short-video visual quality reviewer.",
            "You will receive one rendered screenshot for each ordered source section. Assess only what is visible in those images and the supplied local timing facts. You did not hear audio; do not claim to judge vocal tone or music.",
            "Return only JSON matching the schema. Do not include private reasoning, markdown, code, raw tools, filesystem paths, generated-image ideas, publishing advice, or unsupported claims.",
            "Grade A only if there is no blocking defect and every rubric score is 4 or 5. A still means ready for human review, not automatic export.",
            "If any issue exists, create a finding with real section IDs/time range, the visible failure, why it hurts the viewer, and a permitted correction instruction. Then write reusable_prompt_instruction: the precise upstream instruction that would have prevented the failure on the first attempt.",
            "Permitted corrections: improve source-grounded narration/caption wording, reduce caption density, choose top/bottom safe placement, clarify hook/structure, or correct source-time mapping. Prohibited: B-roll, generated imagery, music, voice cloning, arbitrary effects, external-editor control, publishing, or final export.",
            "Project audience/goal: " + json.dumps({"request": project.request.description}, ensure_ascii=False),
            "Version: " + version.id,
            "Rendered draft: " + draft.id,
            "Local audio facts: total preview duration " + f"{draft.audio_duration_seconds:.3f}s; " + json.dumps(local_timing, ensure_ascii=False),
            _quality_manifest_prompt_line(manifest, version),
        ]
    )


def _quality_manifest_prompt_line(manifest: SourceFrameManifest, version: RevisionVersion) -> str:
    if len(manifest.sections) <= 8:
        payload: object = [
            {
                "section_id": section.id,
                "candidate_start": section.candidate_start,
                "candidate_end": section.candidate_end,
                "sample_candidate_time": round(section.sample_source_time - version.source_start, 3),
                "visible_action": section.visible_action or "not yet labeled",
            }
            for section in manifest.sections
        ]
        return "Ordered source sections and their planned visible action: " + json.dumps(payload, ensure_ascii=False)
    return "Complete manifest identity; exact bounded window sections follow each request: " + json.dumps(
        {
            "schema_version": manifest.schema_version,
            "version_id": manifest.version_id,
            "source_sha256": manifest.source_sha256,
            "source_start": manifest.source_start,
            "source_end": manifest.source_end,
            "section_count": len(manifest.sections),
            "window_count": len(manifest_windows(manifest)),
        },
        ensure_ascii=False,
    )


def _quality_window_prompt(window: ManifestWindow) -> str:
    return "\n".join(
        [
            f"Review bounded window {window.id} ({window.index} of {window.count}).",
            "The images below match these exact ordered sections. Adjacent requests deliberately repeat one overlap section.",
            "Cite only section IDs and candidate-relative times inside this window:",
            json.dumps(
                [
                    {
                        "section_id": section.id,
                        "candidate_start": section.candidate_start,
                        "candidate_end": section.candidate_end,
                        "visible_action": section.visible_action or "not yet labeled",
                    }
                    for section in window.sections
                ],
                ensure_ascii=False,
            ),
        ]
    )


def _validate_window_review(window: ManifestWindow, review: QualityReview) -> None:
    valid_ids = set(window.section_ids)
    candidate_start = window.sections[0].candidate_start
    candidate_end = window.sections[-1].candidate_end
    for finding in review.findings:
        if (
            any(section_id not in valid_ids for section_id in finding.section_ids)
            or finding.candidate_start < candidate_start - 0.01
            or finding.candidate_end > candidate_end + 0.01
        ):
            raise QualityError("Gemini cited quality evidence outside its bounded visual window. Nothing was changed.")


def _aggregate_window_reviews(reviews: list[QualityReview]) -> QualityReview:
    if not reviews:
        raise QualityError("The rendered screenshot review is incomplete. Nothing was changed.")
    if len(reviews) == 1:
        return reviews[0]
    grade_order = {
        QualityGrade.A: 0,
        QualityGrade.B: 1,
        QualityGrade.C: 2,
        QualityGrade.D: 3,
        QualityGrade.F: 4,
    }
    grade = max((review.grade for review in reviews), key=grade_order.__getitem__)
    rubric = QualityRubric(
        **{
            field: min(getattr(review.rubric, field) for review in reviews)
            for field in QualityRubric.model_fields
        }
    )
    findings = []
    seen_findings: set[str] = set()
    for review in reviews:
        for finding in review.findings:
            identity = finding.model_dump_json()
            if identity not in seen_findings:
                seen_findings.add(identity)
                findings.append(finding)
    summary = _bounded_join(
        [f"Window {index}: {review.summary}" for index, review in enumerate(reviews, start=1)],
        1_000,
    )
    instruction = _bounded_join(
        list(dict.fromkeys(review.reusable_prompt_instruction for review in reviews)),
        800,
    )
    return QualityReview(
        grade=grade,
        ready_for_human_approval=all(review.ready_for_human_approval for review in reviews),
        rubric=rubric,
        summary=summary,
        findings=findings,
        reusable_prompt_instruction=instruction,
    )


def _bounded_join(values: list[str], maximum: int) -> str:
    joined = " ".join(value.strip() for value in values if value.strip())
    if len(joined) <= maximum:
        return joined
    return joined[: maximum - 1].rstrip() + "…"


def _sum_quality_usage(usages: list[ProviderUsage]) -> ProviderUsage | None:
    if not usages:
        return None

    def summed(field: str) -> int | None:
        values = [getattr(usage, field) for usage in usages]
        return sum(value for value in values if value is not None) if any(value is not None for value in values) else None

    return ProviderUsage(
        input_tokens=summed("input_tokens"),
        output_tokens=summed("output_tokens"),
        total_tokens=summed("total_tokens"),
    )


def _validate_review_evidence(review: QualityReview, manifest: SourceFrameManifest, version: RevisionVersion) -> None:
    valid_ids = {section.id for section in manifest.sections}
    duration = version.source_end - version.source_start
    for finding in review.findings:
        if any(section_id not in valid_ids for section_id in finding.section_ids):
            raise QualityError("Gemini cited an unknown visual section in its quality review. Nothing was changed.")
        if finding.candidate_end > duration + 0.01:
            raise QualityError("Gemini cited quality evidence outside this short. Nothing was changed.")


def _default_critic(api_key: str, model_name: str) -> GeminiQualityCritic:
    return GeminiImageQualityCritic(api_key, model_name)
