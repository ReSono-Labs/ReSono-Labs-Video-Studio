"""Validated local project-state models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from pathlib import PurePosixPath
import re
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    return datetime.now(UTC)


class ProjectStatus(str, Enum):
    READY = "ready"
    ANALYZING = "analyzing"
    REVIEW = "review"
    RENDERING = "rendering"
    COMPLETE = "complete"
    FAILED = "failed"


class Stage(str, Enum):
    INTAKE = "intake"
    TRANSCRIPTION = "transcription"
    SELECTION = "selection"
    BOUNDARIES = "boundaries"
    REFRAMING = "reframing"
    PREVIEW = "preview"
    EXPORT = "export"
    EDITORIAL_REVIEW = "editorial_review"
    EDITORIAL_RESOLUTION = "editorial_resolution"
    NARRATION = "narration"
    QUALITY = "quality"
    SOCIAL_PACKAGE = "social_package"


class CandidateDecision(str, Enum):
    PENDING = "pending"
    KEEP = "keep"
    REJECT = "reject"


class FramingMode(str, Enum):
    TRACKED_CROP = "tracked_crop"
    FIT_BLUR = "fit_blur"


class SourceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_name: str = Field(min_length=1, max_length=255)
    working_path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    duration_seconds: float = Field(gt=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: float = Field(gt=0)
    has_audio: bool


class TranscriptWord(BaseModel):
    """One spoken word aligned to the local source timeline."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=200)
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("word text cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_times(self) -> "TranscriptWord":
        if self.start >= self.end:
            raise ValueError("word start must be before word end")
        return self


class TranscriptSegment(BaseModel):
    """A contiguous faster-whisper segment with aligned words."""

    model_config = ConfigDict(extra="forbid")

    start: float = Field(ge=0)
    end: float = Field(gt=0)
    text: str = Field(min_length=1, max_length=10_000)
    words: list[TranscriptWord] = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("segment text cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_times(self) -> "TranscriptSegment":
        if self.start >= self.end:
            raise ValueError("segment start must be before segment end")
        return self


class TranscriptionResult(BaseModel):
    """The dependency-injection boundary returned by a local transcriber."""

    model_config = ConfigDict(extra="forbid")

    language: str = Field(min_length=1, max_length=32)
    segments: list[TranscriptSegment] = Field(min_length=1)


class TranscriptDocument(BaseModel):
    """Validated transcript persisted beside one local project source."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    model: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=1, max_length=32)
    duration_seconds: float = Field(gt=0)
    # An empty segment list is the explicit, valid visual-only state. The local
    # transcriber itself still requires words whenever it reports speech.
    segments: list[TranscriptSegment] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_timeline(self) -> "TranscriptDocument":
        previous_segment_end = 0.0
        previous_word_end = 0.0
        for segment in self.segments:
            if segment.start < previous_segment_end:
                raise ValueError("segment timestamps must be monotonic")
            if segment.end > self.duration_seconds:
                raise ValueError("segment timestamp exceeds source duration")
            previous_segment_end = segment.end

            for word in segment.words:
                if word.start < previous_word_end:
                    raise ValueError("word timestamps must be monotonic")
                if word.end > self.duration_seconds:
                    raise ValueError("word timestamp exceeds source duration")
                previous_word_end = word.end
        return self


class ClipRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(default="", max_length=1_000)
    strategy_summary: str = Field(default="", max_length=4_000)


class ScoreDimensions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hook: int = Field(ge=0, le=5)
    self_contained: int = Field(ge=0, le=5)
    value: int = Field(ge=0, le=5)
    ending: int = Field(ge=0, le=5)
    energy: int = Field(ge=0, le=5)
    visual_interest: int = Field(ge=0, le=5)
    request_fit: int = Field(ge=0, le=5)
    overall: float = Field(ge=0, le=5)


class GeminiScoreDimensions(BaseModel):
    """Only the seven rubric dimensions Gemini is permitted to return."""

    model_config = ConfigDict(extra="forbid")

    hook: int = Field(ge=0, le=5)
    self_contained: int = Field(ge=0, le=5)
    value: int = Field(ge=0, le=5)
    ending: int = Field(ge=0, le=5)
    energy: int = Field(ge=0, le=5)
    visual_interest: int = Field(ge=0, le=5)
    request_fit: int = Field(ge=0, le=5)


class GeminiCandidate(BaseModel):
    """A coarse, video-specific suggestion before local boundary correction."""

    model_config = ConfigDict(extra="forbid")

    coarse_start: float = Field(ge=0)
    coarse_end: float = Field(gt=0)
    title: str = Field(min_length=1, max_length=160)
    reason: str = Field(min_length=1, max_length=1_000)
    scores: GeminiScoreDimensions

    @model_validator(mode="after")
    def validate_times(self) -> "GeminiCandidate":
        if self.coarse_start >= self.coarse_end:
            raise ValueError("coarse_start must be before coarse_end")
        return self


class GeminiSelectionResponse(BaseModel):
    """The complete strict JSON response requested from Gemini for one source video."""

    model_config = ConfigDict(extra="forbid")

    candidates: list[GeminiCandidate] = Field(default_factory=list)
    insufficient_reason: str | None = Field(..., max_length=1_000)

    @model_validator(mode="after")
    def validate_candidate_or_reason(self) -> "GeminiSelectionResponse":
        if not self.candidates and not (self.insufficient_reason and self.insufficient_reason.strip()):
            raise ValueError("an empty candidate list requires insufficient_reason")
        if self.candidates and self.insufficient_reason is not None:
            raise ValueError("insufficient_reason must be null when candidates are returned")
        return self


class ClipCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^clip-[0-9]{2}$")
    coarse_start: float = Field(ge=0)
    coarse_end: float = Field(gt=0)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    title: str = Field(min_length=1, max_length=160)
    reason: str = Field(min_length=1, max_length=1_000)
    # This is locally assembled from validated source words. A fixed character
    # ceiling would turn long but valid source-contained candidates into an
    # unrelated output-duration failure.
    transcript: str = ""
    scores: ScoreDimensions
    framing_mode: FramingMode | None = None
    decision: CandidateDecision = CandidateDecision.PENDING
    preview_path: str | None = None
    output_path: str | None = None

    @model_validator(mode="after")
    def validate_times(self) -> "ClipCandidate":
        if self.coarse_start >= self.coarse_end:
            raise ValueError("coarse_start must be before coarse_end")
        if self.start >= self.end:
            raise ValueError("start must be before end")
        return self


class CandidateUpdate(BaseModel):
    """The deliberately small set of local review edits permitted in version 1."""

    model_config = ConfigDict(extra="forbid")

    decision: CandidateDecision | None = None
    start: float | None = Field(default=None, ge=0)
    end: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def require_a_change(self) -> "CandidateUpdate":
        if self.decision is None and self.start is None and self.end is None:
            raise ValueError("Choose a decision or adjust a boundary.")
        return self


class EditorialProjectStatus(str, Enum):
    NOT_STARTED = "not_started"
    REVIEWING = "reviewing"
    RESOLVING = "resolving"
    NARRATING = "narrating"
    READY_FOR_EXPORT = "ready_for_export"
    FAILED = "failed"


class EditorialIndex(BaseModel):
    """Small project-state index for the durable Phase Two files."""

    model_config = ConfigDict(extra="forbid")

    brief_path: str = "editorial/brief.json"
    ledger_path: str = "editorial/revisions.json"
    research_path: str | None = None
    selected_candidate_ids: list[str] = Field(default_factory=list)
    status: EditorialProjectStatus = EditorialProjectStatus.NOT_STARTED

    @field_validator("selected_candidate_ids")
    @classmethod
    def validate_candidate_ids(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("editorial candidate IDs must be unique")
        for candidate_id in values:
            if not candidate_id.startswith("clip-") or not candidate_id[5:].isdigit():
                raise ValueError("editorial candidate ID is invalid")
        return values


class EditorialAudioPolicy(str, Enum):
    PRESERVE_SOURCE_AUDIO = "preserve_source_audio"
    CLEAN_SOURCE_AUDIO = "clean_source_audio"
    NO_AUDIO = "no_audio"


class EditorialBrief(BaseModel):
    """The small, local-only brief used by later human-guided revisions."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    audience: str = Field(default="", max_length=500)
    business_goal: str = Field(default="", max_length=500)
    platforms: list[str] = Field(default_factory=list, max_length=8)
    brand_voice: str = Field(default="", max_length=500)
    call_to_action: str = Field(default="", max_length=500)
    approved_claims: list[str] = Field(default_factory=list, max_length=50)
    prohibited_claims: list[str] = Field(default_factory=list, max_length=50)
    required_terms: list[str] = Field(default_factory=list, max_length=50)
    avoided_terms: list[str] = Field(default_factory=list, max_length=50)
    reference_urls: list[str] = Field(default_factory=list, max_length=20)
    audio_policy: EditorialAudioPolicy = EditorialAudioPolicy.PRESERVE_SOURCE_AUDIO
    grounded_research_enabled: bool = False
    outcome_type: str = Field(default="", max_length=100)
    strategy_summary: str = Field(default="", max_length=4_000)

    @field_validator("platforms", "approved_claims", "prohibited_claims", "required_terms", "avoided_terms")
    @classmethod
    def validate_text_lists(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("editorial list values cannot be blank")
        if len({value.casefold() for value in normalized}) != len(normalized):
            raise ValueError("editorial list values must be unique")
        return normalized

    @field_validator("reference_urls")
    @classmethod
    def validate_reference_urls(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if len(set(normalized)) != len(normalized):
            raise ValueError("reference URLs must be unique")
        for value in normalized:
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("reference URLs must be absolute HTTP(S) URLs")
        return normalized


class CreativeDirectionInput(BaseModel):
    """Plain-language, local-only direction for one selected social clip."""

    model_config = ConfigDict(extra="forbid")

    audience: str = Field(default="", max_length=500)
    narration_enabled: bool = True
    text_enabled: bool = True
    narration_direction: str = Field(default="", max_length=500)
    text_direction: str = Field(default="", max_length=500)
    use_current_research: bool = False


class ProjectCreativeDirection(CreativeDirectionInput):
    """Shared direction inherited by every selected clip unless overridden."""

    updated_at: datetime | None = None


class CandidateCreativeDirection(CreativeDirectionInput):
    """Durable local creative direction associated with exactly one clip."""

    candidate_id: str = Field(pattern=r"^clip-[0-9]+$")
    updated_at: datetime | None = None


class CreativeDirectionDocument(BaseModel):
    """One compact local file containing the current direction per selected clip."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    shared: ProjectCreativeDirection = Field(default_factory=ProjectCreativeDirection)
    directions: list[CandidateCreativeDirection] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_candidates(self) -> "CreativeDirectionDocument":
        ids = [direction.candidate_id for direction in self.directions]
        if len(ids) != len(set(ids)):
            raise ValueError("creative directions cannot repeat a candidate")
        return self


class PresentationMode(str, Enum):
    ASSISTED = "assisted"
    ADVANCED = "advanced"


class InterviewRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


class VideoOutcomeType(str, Enum):
    TEACH = "teach"
    DEMONSTRATE = "demonstrate"
    PROOF = "proof"
    THOUGHT_LEADERSHIP = "thought_leadership"
    PROMOTE = "promote"
    ANNOUNCE = "announce"
    ENGAGE = "engage"


class StrategyBrief(BaseModel):
    """Partial or ready project strategy produced by the planning interview."""

    model_config = ConfigDict(extra="forbid")

    outcome_type: VideoOutcomeType | None = None
    audience: str = Field(default="", max_length=500)
    industry: str = Field(default="", max_length=200)
    destinations: list[str] = Field(default_factory=list, max_length=8)
    viewer_outcome: str = Field(default="", max_length=800)
    key_points: list[str] = Field(default_factory=list, max_length=12)
    tone: str = Field(default="", max_length=300)
    call_to_action: str = Field(default="", max_length=500)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    recommended_structure: list[str] = Field(default_factory=list, max_length=8)
    duration_guidance: str = Field(default="", max_length=300)


class PlanningCitation(BaseModel):
    """One public source returned by planning-time URL/Search tools."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2_000)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("planning citation URL must be an absolute HTTP(S) URL")
        return value


class PlanningResearchRecord(BaseModel):
    """Durable disclosure and citations for one user-authorized planning turn."""

    model_config = ConfigDict(extra="forbid")

    requested_at: datetime = Field(default_factory=utc_now)
    tools: list[str] = Field(default_factory=list, max_length=2)
    queries: list[str] = Field(default_factory=list, max_length=20)
    citations: list[PlanningCitation] = Field(default_factory=list, max_length=50)

    @field_validator("tools")
    @classmethod
    def validate_tools(cls, values: list[str]) -> list[str]:
        allowed = {"google_search", "url_context"}
        if any(value not in allowed for value in values):
            raise ValueError("unsupported planning research tool")
        return list(dict.fromkeys(values))


class InterviewMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: InterviewRole
    text: str = Field(min_length=1, max_length=4_000)
    created_at: datetime = Field(default_factory=utc_now)


class InterviewDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    mode: PresentationMode = PresentationMode.ASSISTED
    ready: bool = False
    suggest_advanced: bool = False
    messages: list[InterviewMessage] = Field(default_factory=list)
    brief: StrategyBrief = Field(default_factory=StrategyBrief)
    research: list[PlanningResearchRecord] = Field(default_factory=list, max_length=20)
    plan_updated_at: datetime | None = None
    plan_update_note: str = Field(default="", max_length=300)
    updated_at: datetime = Field(default_factory=utc_now)


class InterviewTurnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4_000)
    use_web_research: bool = False

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Write a message before sending it.")
        return value


class InterviewModeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: PresentationMode


class InterviewTurnResponse(BaseModel):
    """Strict provider result: concise guidance, at most one question, and the current brief."""

    model_config = ConfigDict(extra="forbid")

    assistant_message: str = Field(min_length=1, max_length=2_000)
    ready: bool
    next_question: str | None = Field(default=None, max_length=500)
    suggested_answers: list[str] = Field(default_factory=list, max_length=3)
    suggest_advanced: bool = False
    brief: StrategyBrief

    @model_validator(mode="after")
    def validate_question(self) -> "InterviewTurnResponse":
        if self.ready and self.next_question:
            raise ValueError("a ready interview cannot require another question")
        return self


class InterviewPlanUpdate(BaseModel):
    """Optional local bookkeeping extracted from a natural interview reply."""

    model_config = ConfigDict(extra="forbid")

    ready: bool
    suggest_advanced: bool = False
    brief: StrategyBrief


class EditorialNoteIntent(str, Enum):
    START_EARLIER = "start_earlier"
    START_LATER = "start_later"
    END_EARLIER = "end_earlier"
    END_LATER = "end_later"
    REMOVE_SECOND_HALF = "remove_second_half"
    KEEP_AS_IS = "keep_as_is"
    CLARIFY_HOOK = "clarify_hook"
    CAPTION_OR_OVERLAY = "caption_or_overlay"
    AUDIO_CLEANUP = "audio_cleanup"
    OTHER = "other"


class EditorialNoteCreate(BaseModel):
    """Validated local user input for a new timestamped editorial note."""

    model_config = ConfigDict(extra="forbid")

    intent: EditorialNoteIntent
    source_time: float = Field(ge=0)
    candidate_time: float | None = Field(default=None, ge=0)
    text: str = Field(default="", max_length=1_000)
    ready: bool = False

    @model_validator(mode="after")
    def validate_other_text(self) -> "EditorialNoteCreate":
        if self.intent is EditorialNoteIntent.OTHER and not self.text.strip():
            raise ValueError("an 'other' editorial note requires a short explanation")
        return self


class EditorialNoteUpdate(BaseModel):
    """The limited mutable surface for an unresolved local note."""

    model_config = ConfigDict(extra="forbid")

    intent: EditorialNoteIntent | None = None
    source_time: float | None = Field(default=None, ge=0)
    candidate_time: float | None = Field(default=None, ge=0)
    text: str | None = Field(default=None, max_length=1_000)
    ready: bool | None = None

    @model_validator(mode="after")
    def require_change(self) -> "EditorialNoteUpdate":
        if not self.model_fields_set:
            raise ValueError("Choose a note field to update.")
        return self


class EditorialNote(BaseModel):
    """A durable user comment anchored to one candidate revision and source time."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^note-[a-z0-9]{12}$")
    candidate_id: str = Field(pattern=r"^clip-[0-9]{2}$")
    version_id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    intent: EditorialNoteIntent
    source_time: float = Field(ge=0)
    candidate_time: float | None = Field(default=None, ge=0)
    text: str = Field(default="", max_length=1_000)
    ready: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_note(self) -> "EditorialNote":
        if not self.version_id.startswith(f"{self.candidate_id}-"):
            raise ValueError("editorial note version does not match its candidate")
        if self.intent is EditorialNoteIntent.OTHER and not self.text.strip():
            raise ValueError("an 'other' editorial note requires a short explanation")
        if self.updated_at < self.created_at:
            raise ValueError("editorial note update time cannot precede creation")
        return self


class RevisionEvidenceKind(str, Enum):
    TRANSCRIPT = "transcript"
    VISUAL = "visual"


class RevisionEvidenceSupport(str, Enum):
    BOUNDARY = "boundary"
    OVERLAY = "overlay"
    NARRATION = "narration"


class RevisionEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RevisionEvidenceKind
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    supports: RevisionEvidenceSupport

    @model_validator(mode="after")
    def validate_times(self) -> "RevisionEvidence":
        if self.start >= self.end:
            raise ValueError("revision evidence start must be before end")
        return self


class ProviderUsage(BaseModel):
    """Exact provider metadata only when returned by that provider."""

    model_config = ConfigDict(extra="forbid")

    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def require_usage_value(self) -> "ProviderUsage":
        if self.input_tokens is None and self.output_tokens is None and self.total_tokens is None:
            raise ValueError("provider usage requires at least one returned value")
        return self


class ProviderFailureCategory(str, Enum):
    QUOTA_OR_RATE_LIMIT = "quota_or_rate_limit"
    AUTHENTICATION = "authentication"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    INVALID_RESPONSE = "invalid_response"


class ProviderFailureRecord(BaseModel):
    """Sanitized provider diagnostics; never a request, response, prompt, or credential."""

    model_config = ConfigDict(extra="forbid")

    occurred_at: datetime = Field(default_factory=utc_now)
    operation: str = Field(min_length=1, max_length=60)
    candidate_id: str | None = Field(default=None, pattern=r"^clip-[0-9]+$")
    model: str = Field(min_length=1, max_length=200)
    http_status: int | None = Field(default=None, ge=100, le=599)
    category: ProviderFailureCategory
    retry_after_seconds: int | None = Field(default=None, ge=0, le=86_400)


class EditorialAction(str, Enum):
    APPROVE_AS_IS = "approve_as_is"
    ADJUST_CONTIGUOUS_RANGE = "adjust_contiguous_range"
    NEEDS_USER_CLARIFICATION = "needs_user_clarification"


class EditorialCaptionPolicy(str, Enum):
    SPOKEN_CAPTIONS = "spoken_captions"
    NONE = "none"


class EditorialOverlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=180)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    evidence_index: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_times(self) -> "EditorialOverlay":
        if self.start >= self.end:
            raise ValueError("editorial overlay start must be before end")
        return self


class EditorialRevisionPlan(BaseModel):
    """Strict future Gemini response model; Phase 7 only stores no plan yet."""

    model_config = ConfigDict(extra="forbid")

    action: EditorialAction
    source_start: float | None = Field(default=None, ge=0)
    source_end: float | None = Field(default=None, gt=0)
    decision_summary: str = Field(min_length=1, max_length=1_000)
    evidence: list[RevisionEvidence] = Field(default_factory=list, max_length=20)
    overlay: EditorialOverlay | None = None
    caption_policy: EditorialCaptionPolicy
    audio_policy: EditorialAudioPolicy
    insufficient_reason: str | None = Field(default=None, max_length=1_000)

    @model_validator(mode="after")
    def validate_action_shape(self) -> "EditorialRevisionPlan":
        if self.action is EditorialAction.NEEDS_USER_CLARIFICATION:
            if not (self.insufficient_reason and self.insufficient_reason.strip()):
                raise ValueError("a clarification action requires an insufficient_reason")
            if self.source_start is not None or self.source_end is not None:
                raise ValueError("a clarification action must not include replacement boundaries")
            return self
        if self.source_start is None or self.source_end is None or self.source_start >= self.source_end:
            raise ValueError("an editorial decision requires a valid source range")
        if self.insufficient_reason is not None:
            raise ValueError("an editorial decision cannot include an insufficient_reason")
        if not self.evidence:
            raise ValueError("an editorial decision requires source evidence")
        if self.overlay is not None and self.overlay.evidence_index >= len(self.evidence):
            raise ValueError("editorial overlay references missing evidence")
        return self


class GeminiEditorialResponse(BaseModel):
    """The complete, source-bound JSON envelope Gemini must return for one revision."""

    model_config = ConfigDict(extra="forbid")

    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    candidate_id: str = Field(pattern=r"^clip-[0-9]{2}$")
    version_id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    context_start: float = Field(ge=0)
    context_end: float = Field(gt=0)
    plan: EditorialRevisionPlan

    @model_validator(mode="after")
    def validate_context_and_version(self) -> "GeminiEditorialResponse":
        if self.context_start >= self.context_end:
            raise ValueError("editorial context start must be before context end")
        if not self.version_id.startswith(f"{self.candidate_id}-"):
            raise ValueError("editorial response version does not match its candidate")
        return self


class NarrationVoice(str, Enum):
    """Small allow-list of Gemini built-in voices suitable for business narration."""

    KORE = "Kore"
    AOEDE = "Aoede"
    CHARON = "Charon"


class NarrationDeliveryStyle(str, Enum):
    CLEAR_CONFIDENT = "clear_confident"
    WARM_CONVERSATIONAL = "warm_conversational"
    ENERGETIC_EXPERT = "energetic_expert"


class CaptionPlacement(str, Enum):
    """The only two safe, documented placements for a timed narration caption."""

    TOP = "top"
    BOTTOM = "bottom"


class CaptionMode(str, Enum):
    """The creative presentation Gemini can select for one spoken caption phrase."""

    NONE = "none"
    PHRASE = "phrase"
    WORD_SEQUENCE = "word_sequence"
    HOLD_TO_BEAT_END = "hold_to_beat_end"


class NarrationTimebase(str, Enum):
    """Explicit coordinate system for narration plan timestamps."""

    CANDIDATE_RELATIVE = "candidate_relative"
    SOURCE_ABSOLUTE = "source_absolute"


class NarrationAlignmentStatus(str, Enum):
    """Truthful local state of generated-audio word alignment."""

    NOT_ATTEMPTED = "not_attempted"
    AVAILABLE_UNVALIDATED = "available_unvalidated"
    AVAILABLE_VALIDATED = "available_validated"
    UNAVAILABLE = "unavailable"


class NarrationSegmentKind(str, Enum):
    """Whether one complete-timeline interval contains speech or deliberate quiet."""

    SPEECH = "speech"
    INTENTIONAL_SILENCE = "intentional_silence"


class FrameSectionReason(str, Enum):
    """Why local code selected one real source screenshot for a section."""

    OPENING = "opening"
    CLOSING = "closing"
    LOCAL_VISUAL_CHANGE = "local_visual_change"
    COVERAGE_SAMPLE = "coverage_sample"


class SourceFrameSection(BaseModel):
    """One durable image/time anchor inside the selected short."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^section-[0-9]+$")
    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    candidate_start: float = Field(ge=0)
    candidate_end: float = Field(gt=0)
    sample_source_time: float = Field(ge=0)
    source_frame_path: str
    selection_reason: FrameSectionReason
    visible_action: str | None = Field(default=None, max_length=300)

    @field_validator("source_frame_path")
    @classmethod
    def validate_frame_path(cls, value: str) -> str:
        return _safe_relative_artifact_path(value)

    @field_validator("visible_action")
    @classmethod
    def normalize_visible_action(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("visible action cannot be blank")
        return normalized

    @model_validator(mode="after")
    def validate_section_times(self) -> "SourceFrameSection":
        if self.source_start >= self.source_end or self.candidate_start >= self.candidate_end:
            raise ValueError("source frame section boundaries are invalid")
        if not self.source_start <= self.sample_source_time <= self.source_end:
            raise ValueError("source frame sample must be inside its source section")
        return self


class SourceFrameManifest(BaseModel):
    """Versioned local image map used by editorial planning and visual critique."""

    model_config = ConfigDict(extra="forbid")

    # Missing means the legacy schema. Version 2 removes the old global
    # eight-section ceiling; provider requests page this complete local record.
    schema_version: int = Field(default=1, ge=1, le=2)
    version_id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    sections: list[SourceFrameSection] = Field(min_length=1)
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_manifest(self) -> "SourceFrameManifest":
        if self.source_start >= self.source_end:
            raise ValueError("source frame manifest boundaries are invalid")
        section_numbers = [int(section.id.removeprefix("section-")) for section in self.sections]
        if section_numbers != list(range(1, len(self.sections) + 1)):
            raise ValueError("source frame sections must use ordered stable IDs")
        prior_end = self.source_start
        for index, section in enumerate(self.sections):
            if abs(section.source_start - prior_end) > 0.01:
                raise ValueError("source frame sections must cover the selected interval contiguously")
            if section.source_start < self.source_start or section.source_end > self.source_end:
                raise ValueError("source frame section exceeds selected interval")
            if abs(section.candidate_start - (section.source_start - self.source_start)) > 0.01:
                raise ValueError("source frame candidate time is inconsistent")
            if abs(section.candidate_end - (section.source_end - self.source_start)) > 0.01:
                raise ValueError("source frame candidate end is inconsistent")
            prior_end = section.source_end
            if index == 0 and section.selection_reason is not FrameSectionReason.OPENING:
                raise ValueError("first source frame section must be opening")
            if (
                len(self.sections) > 1
                and index == len(self.sections) - 1
                and section.selection_reason is not FrameSectionReason.CLOSING
            ):
                raise ValueError("last source frame section must be closing")
        if abs(prior_end - self.source_end) > 0.01:
            raise ValueError("source frame sections must reach the selected interval end")
        return self


class NarrationRequest(BaseModel):
    """The bounded, user-chosen controls for one local AI narration draft."""

    model_config = ConfigDict(extra="forbid")

    voice: NarrationVoice = NarrationVoice.KORE
    delivery_style: NarrationDeliveryStyle = NarrationDeliveryStyle.CLEAR_CONFIDENT
    use_current_research: bool = False
    audience: str = Field(default="", max_length=500)
    extra_direction: str = Field(default="", max_length=500)
    text_direction: str = Field(default="", max_length=500)


class ResearchCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2_000)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("citation URL must be an absolute HTTP(S) URL")
        return value


class NarrationBeat(BaseModel):
    """One semantic interval in the complete narration timeline.

    The historic ``beat`` name remains in the persisted JSON field so saved
    projects stay readable. New schema-version-3 plans use ``kind`` to
    distinguish Gemini speech work units from explicit, visually justified
    intentional silence.
    """

    model_config = ConfigDict(extra="forbid")

    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    kind: NarrationSegmentKind = NarrationSegmentKind.SPEECH
    spoken_text: str = Field(default="", max_length=2_000)
    silence_reason: str = Field(default="", max_length=300)
    # An empty caption deliberately means no overlay for this visual beat.
    # When populated, it is a short exact phrase from spoken_text.
    caption_text: str = Field(min_length=0, max_length=72)
    emphasized_text: str = Field(min_length=0, max_length=40)
    placement: CaptionPlacement
    caption_mode: CaptionMode = CaptionMode.PHRASE
    section_ids: list[str] = Field(default_factory=list, min_length=0)
    visible_action: str | None = Field(default=None, max_length=300)
    actual_audio_duration_seconds: float | None = Field(default=None, gt=0, le=30)
    pcm_duration_seconds: float | None = Field(default=None, gt=0)
    audible_start_seconds: float | None = Field(default=None, ge=0)
    audible_end_seconds: float | None = Field(default=None, gt=0)
    scheduled_start_seconds: float | None = Field(default=None, ge=0)
    scheduled_end_seconds: float | None = Field(default=None, gt=0)
    alignment_status: NarrationAlignmentStatus = NarrationAlignmentStatus.NOT_ATTEMPTED

    @field_validator("spoken_text")
    @classmethod
    def normalize_beat_text(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("caption_text", "emphasized_text", "silence_reason")
    @classmethod
    def normalize_optional_beat_text(cls, value: str) -> str:
        """Preserve an intentional empty caption for a model-selected no-text beat."""

        return " ".join(value.split())

    @model_validator(mode="after")
    def validate_beat(self) -> "NarrationBeat":
        if self.source_start >= self.source_end:
            raise ValueError("narration beat start must be before end")
        if self.kind is NarrationSegmentKind.SPEECH:
            if not self.spoken_text:
                raise ValueError("a speech segment requires spoken text")
            if self.silence_reason:
                raise ValueError("a speech segment cannot include a silence reason")
        else:
            if self.spoken_text:
                raise ValueError("an intentional-silence segment cannot include spoken text")
            if not self.silence_reason:
                raise ValueError("an intentional-silence segment requires a visible reason")
            if self.caption_text or self.emphasized_text or self.caption_mode is not CaptionMode.NONE:
                raise ValueError("an intentional-silence segment cannot include a caption")
            if any(
                value is not None
                for value in (
                    self.actual_audio_duration_seconds,
                    self.pcm_duration_seconds,
                    self.audible_start_seconds,
                    self.audible_end_seconds,
                )
            ):
                raise ValueError("an intentional-silence segment cannot claim generated audio")
        if not self.caption_text and (self.emphasized_text or self.caption_mode is not CaptionMode.NONE):
            raise ValueError("a beat without a caption must use mode none and no emphasized text")
        if self.caption_text and self.caption_mode is CaptionMode.NONE:
            raise ValueError("a caption phrase cannot use mode none")
        if self.caption_text and (not self.emphasized_text or self.emphasized_text.casefold() not in self.caption_text.casefold()):
            raise ValueError("narration beat emphasis must appear in the caption")
        if self.visible_action is not None and not self.visible_action.strip():
            raise ValueError("narration beat visible action cannot be blank")
        if any(not re.fullmatch(r"section-[0-9]+", section_id) for section_id in self.section_ids):
            raise ValueError("narration beat section IDs are invalid")
        if len(self.section_ids) != len(set(self.section_ids)):
            raise ValueError("narration beat cannot repeat a section ID")
        if (self.audible_start_seconds is None) != (self.audible_end_seconds is None):
            raise ValueError("narration audible bounds must be recorded together")
        if (
            self.audible_start_seconds is not None
            and self.audible_end_seconds is not None
            and self.audible_start_seconds >= self.audible_end_seconds
        ):
            raise ValueError("narration audible start must be before audible end")
        if (self.scheduled_start_seconds is None) != (self.scheduled_end_seconds is None):
            raise ValueError("narration scheduled bounds must be recorded together")
        if (
            self.scheduled_start_seconds is not None
            and self.scheduled_end_seconds is not None
            and self.scheduled_start_seconds >= self.scheduled_end_seconds
        ):
            raise ValueError("narration scheduled start must be before scheduled end")
        return self


class NarrationPlan(BaseModel):
    """Strict Gemini creative-director response before TTS can run."""

    model_config = ConfigDict(extra="forbid")

    # Missing means a pre-correction absolute-source plan.
    schema_version: int = Field(default=1, ge=1, le=3)
    # Existing persisted plans predate an explicit provider timebase and used
    # absolute source coordinates. The default keeps those records readable.
    # Every new Gemini wire response must explicitly declare candidate_relative.
    timebase: NarrationTimebase = NarrationTimebase.SOURCE_ABSOLUTE
    script: str = Field(min_length=1)
    delivery_instruction: str = Field(min_length=10, max_length=500)
    voice: NarrationVoice
    rationale: str = Field(min_length=10, max_length=1_000)
    evidence: list[RevisionEvidence] = Field(min_length=1)
    beats: list[NarrationBeat] = Field(default_factory=list, min_length=1)

    @field_validator("script", "delivery_instruction", "rationale")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("narration text cannot be blank")
        return normalized


class NarrationArtifacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audio_path: str
    preview_path: str
    caption_path: str | None = None
    frame_manifest_path: str | None = None
    correction_record_path: str | None = None
    output_path: str | None = None

    @field_validator("audio_path", "preview_path", "caption_path", "frame_manifest_path", "correction_record_path", "output_path")
    @classmethod
    def validate_paths(cls, value: str | None) -> str | None:
        return _safe_relative_artifact_path(value) if value is not None else None


class QualityGrade(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"


class QualityCriterion(str, Enum):
    VISUAL_VOICE = "visual_voice_correspondence"
    AUDIO_FLOW = "audio_flow"
    CAPTION_LEGIBILITY = "caption_legibility"
    SOURCE_INTEGRITY = "source_integrity"
    HOOK_STRUCTURE = "hook_structure"
    SOCIAL_POLISH = "social_polish"


class QualityRubric(BaseModel):
    """Six explicit, bounded quality dimensions for one rendered draft."""

    model_config = ConfigDict(extra="forbid")

    visual_voice_correspondence: int = Field(ge=0, le=5)
    audio_flow: int = Field(ge=0, le=5)
    caption_legibility: int = Field(ge=0, le=5)
    source_integrity: int = Field(ge=0, le=5)
    hook_structure: int = Field(ge=0, le=5)
    social_polish: int = Field(ge=0, le=5)

    def all_at_least_four(self) -> bool:
        return all(value >= 4 for value in self.model_dump().values())


class QualityFinding(BaseModel):
    """A concise, observable issue tied to real rendered image evidence."""

    model_config = ConfigDict(extra="forbid")

    section_ids: list[str] = Field(min_length=1)
    candidate_start: float = Field(ge=0)
    candidate_end: float = Field(gt=0)
    criterion: QualityCriterion
    blocking: bool
    failure: str = Field(min_length=8, max_length=600)
    viewer_impact: str = Field(min_length=8, max_length=600)
    correction_instruction: str = Field(min_length=8, max_length=600)

    @model_validator(mode="after")
    def validate_quality_finding(self) -> "QualityFinding":
        if self.candidate_start >= self.candidate_end:
            raise ValueError("quality finding boundaries are invalid")
        if any(not re.fullmatch(r"section-[0-9]+", section_id) for section_id in self.section_ids):
            raise ValueError("quality finding section IDs are invalid")
        return self


class QualityReview(BaseModel):
    """Persisted, human-readable Gemini critique for one image-review attempt."""

    model_config = ConfigDict(extra="forbid")

    attempt: int = Field(default=0, ge=0, le=6)
    grade: QualityGrade
    ready_for_human_approval: bool
    rubric: QualityRubric
    summary: str = Field(min_length=8, max_length=1_000)
    findings: list[QualityFinding] = Field(default_factory=list)
    reusable_prompt_instruction: str = Field(min_length=8, max_length=800)
    rendered_frame_paths: list[str] = Field(default_factory=list)
    usage: ProviderUsage | None = None
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("summary", "reusable_prompt_instruction")
    @classmethod
    def normalize_quality_text(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("quality review text cannot be blank")
        return normalized

    @field_validator("rendered_frame_paths")
    @classmethod
    def validate_rendered_paths(cls, paths: list[str]) -> list[str]:
        return [_safe_relative_artifact_path(path) for path in paths]

    @model_validator(mode="after")
    def validate_quality_grade(self) -> "QualityReview":
        has_blocking = any(finding.blocking for finding in self.findings)
        if self.ready_for_human_approval:
            if self.grade is not QualityGrade.A or has_blocking or not self.rubric.all_at_least_four():
                raise ValueError("an approval-ready quality review must be a clean A")
        elif self.grade is QualityGrade.A:
            raise ValueError("an A quality review must be approval-ready")
        return self


class NarrationDraft(BaseModel):
    """One immutable local narration/audio-preview pair attached to a revision."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^narration-[1-9][0-9]*$")
    request: NarrationRequest
    plan: NarrationPlan
    estimated_word_count: int = Field(ge=1)
    audio_duration_seconds: float = Field(gt=0)
    research_queries: list[str] = Field(default_factory=list, max_length=20)
    citations: list[ResearchCitation] = Field(default_factory=list, max_length=50)
    script_usage: ProviderUsage | None = None
    tts_usage: ProviderUsage | None = None
    tts_usages: list[ProviderUsage] = Field(default_factory=list)
    quality_reviews: list[QualityReview] = Field(default_factory=list, max_length=6)
    artifacts: NarrationArtifacts
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("research_queries")
    @classmethod
    def validate_queries(cls, values: list[str]) -> list[str]:
        normalized = [" ".join(value.split()) for value in values]
        if any(not value for value in normalized):
            raise ValueError("research queries cannot be blank")
        return normalized


def _safe_relative_artifact_path(value: str) -> str:
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or path.name in {"", "."}:
        raise ValueError("editorial artifact path must be a safe relative path")
    return value


class RevisionArtifacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preview_path: str
    context_proxy_path: str | None = None
    context_proxy_paths: list[str] = Field(default_factory=list)
    output_path: str | None = None

    @field_validator("preview_path")
    @classmethod
    def validate_preview_path(cls, value: str) -> str:
        return _safe_relative_artifact_path(value)

    @field_validator("context_proxy_path", "output_path")
    @classmethod
    def validate_optional_paths(cls, value: str | None) -> str | None:
        return _safe_relative_artifact_path(value) if value is not None else None

    @field_validator("context_proxy_paths")
    @classmethod
    def validate_context_paths(cls, values: list[str]) -> list[str]:
        return [_safe_relative_artifact_path(value) for value in values]


class RevisionVersion(BaseModel):
    """An immutable candidate version in the local append-only revision history."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    parent_id: str | None = Field(default=None, pattern=r"^clip-[0-9]{2}-v[1-9][0-9]*$")
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_start: float = Field(ge=0)
    source_end: float = Field(gt=0)
    note_ids: list[str] = Field(default_factory=list, max_length=100)
    request_summary: str | None = Field(default=None, max_length=10_000)
    decision_summary: str = Field(min_length=1, max_length=1_000)
    evidence: list[RevisionEvidence] = Field(default_factory=list, max_length=20)
    plan: EditorialRevisionPlan | None = None
    usage: ProviderUsage | None = None
    artifacts: RevisionArtifacts
    narration_drafts: list[NarrationDraft] = Field(default_factory=list, max_length=8)
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_version(self) -> "RevisionVersion":
        if self.source_start >= self.source_end:
            raise ValueError("revision version start must be before end")
        candidate_id = self.id.split("-v", maxsplit=1)[0]
        if self.parent_id is not None and not self.parent_id.startswith(f"{candidate_id}-"):
            raise ValueError("revision parent must belong to the same candidate")
        if len(self.note_ids) != len(set(self.note_ids)):
            raise ValueError("revision version cannot repeat note IDs")
        narration_ids = [draft.id for draft in self.narration_drafts]
        if len(narration_ids) != len(set(narration_ids)):
            raise ValueError("revision version cannot repeat narration draft IDs")
        return self


class CandidateRevisionHistory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(pattern=r"^clip-[0-9]{2}$")
    notes: list[EditorialNote] = Field(default_factory=list, max_length=200)
    versions: list[RevisionVersion] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_history(self) -> "CandidateRevisionHistory":
        note_ids = [note.id for note in self.notes]
        if len(note_ids) != len(set(note_ids)):
            raise ValueError("editorial note IDs must be unique")
        known_versions: set[str] = set()
        for index, version in enumerate(self.versions):
            if not version.id.startswith(f"{self.candidate_id}-"):
                raise ValueError("revision version belongs to a different candidate")
            if version.id in known_versions:
                raise ValueError("revision version IDs must be unique")
            if index == 0 and (version.id != f"{self.candidate_id}-v1" or version.parent_id is not None):
                raise ValueError("the initial revision version must be v1 without a parent")
            if index > 0 and version.parent_id not in known_versions:
                raise ValueError("a revision parent must be an earlier version")
            if any(note_id not in note_ids for note_id in version.note_ids):
                raise ValueError("revision version references an unknown note")
            known_versions.add(version.id)
        for note in self.notes:
            if note.candidate_id != self.candidate_id or note.version_id not in known_versions:
                raise ValueError("editorial note does not belong to this candidate history")
        return self


class EditorialLedger(BaseModel):
    """One local, append-only ledger containing histories for selected candidates."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    histories: list[CandidateRevisionHistory] = Field(default_factory=list)

    @field_validator("histories")
    @classmethod
    def validate_histories(cls, values: list[CandidateRevisionHistory]) -> list[CandidateRevisionHistory]:
        candidate_ids = [history.candidate_id for history in values]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("editorial ledger cannot repeat candidate histories")
        return values

    @model_validator(mode="after")
    def validate_source_hashes(self) -> "EditorialLedger":
        if any(
            version.source_sha256 != self.source_sha256
            for history in self.histories
            for version in history.versions
        ):
            raise ValueError("all revision versions must match the ledger source hash")
        return self


class ResearchRecord(BaseModel):
    """Planned Phase 10 persistence contract; no research is run in Phase 7."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    citations: list[ResearchCitation] = Field(default_factory=list, max_length=50)
    search_queries: list[str] = Field(default_factory=list, max_length=20)
    usage: ProviderUsage | None = None


class OperationKind(str, Enum):
    ANALYSIS = "analysis"
    DRAFTS = "drafts"
    EDITORIAL = "editorial"
    EXPORT = "export"
    QUALITY = "quality"


class DraftQueueItemStatus(str, Enum):
    WAITING = "waiting"
    CREATING = "creating"
    DRAFT_READY = "draft_ready"
    FAILED = "failed"


class DraftQueueItem(BaseModel):
    """Truthful durable state for one kept clip in a user-started draft batch."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(pattern=r"^clip-[0-9]+$")
    status: DraftQueueItemStatus = DraftQueueItemStatus.WAITING
    error: str | None = Field(default=None, max_length=500)


class DraftQueueRequest(BaseModel):
    """The bounded shared voice controls for one sequential local draft batch."""

    model_config = ConfigDict(extra="forbid")

    candidate_ids: list[str] = Field(default_factory=list, max_length=100)
    voice: NarrationVoice = NarrationVoice.KORE
    delivery_style: NarrationDeliveryStyle = NarrationDeliveryStyle.CLEAR_CONFIDENT

    @field_validator("candidate_ids")
    @classmethod
    def validate_candidate_ids(cls, values: list[str]) -> list[str]:
        if any(not re.fullmatch(r"clip-[0-9]+", value) for value in values):
            raise ValueError("draft queue candidate ID is invalid")
        if len(values) != len(set(values)):
            raise ValueError("draft queue candidate IDs must be unique")
        return values


class DraftQueue(BaseModel):
    """One locally persisted, sequential batch; browser memory is never authoritative."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-f0-9]{12}$")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    voice: NarrationVoice = NarrationVoice.KORE
    delivery_style: NarrationDeliveryStyle = NarrationDeliveryStyle.CLEAR_CONFIDENT
    items: list[DraftQueueItem] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_unique_candidates(self) -> "DraftQueue":
        ids = [item.candidate_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("draft queue cannot repeat a candidate")
        return self


class ActiveOperation(BaseModel):
    """Small durable progress record for the one local background operation."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-f0-9]{12}$")
    kind: OperationKind
    stage: Stage
    milestone: str = Field(min_length=1, max_length=300)
    started_at: datetime = Field(default_factory=utc_now)
    heartbeat_at: datetime = Field(default_factory=utc_now)
    completed_units: int = Field(default=0, ge=0)
    total_units: int = Field(default=1, ge=1)
    current_unit: str | None = Field(default=None, max_length=300)
    candidate_id: str | None = Field(default=None, pattern=r"^clip-[0-9]+$")
    retryable: bool = False
    cancel_requested: bool = False

    @model_validator(mode="after")
    def validate_progress(self) -> "ActiveOperation":
        if self.completed_units > self.total_units:
            raise ValueError("operation progress cannot exceed its total")
        return self


class ProjectState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    id: str = Field(pattern=r"^[a-z0-9]{12}$")
    display_name: str | None = Field(default=None, max_length=100)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    state_revision: int = Field(default=0, ge=0)
    status: ProjectStatus = ProjectStatus.READY
    active_stage: Stage | None = None
    active_operation: ActiveOperation | None = None
    draft_queue: DraftQueue | None = None
    last_provider_failure: ProviderFailureRecord | None = None
    active_candidate_id: str | None = Field(default=None, pattern=r"^clip-[0-9]+$")
    last_error_candidate_id: str | None = Field(default=None, pattern=r"^clip-[0-9]+$")
    source: SourceInfo
    request: ClipRequest = Field(default_factory=ClipRequest)
    candidates: list[ClipCandidate] = Field(default_factory=list)
    editorial: EditorialIndex | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    completed_stages: list[Stage] = Field(default_factory=list)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("project display name cannot be blank")
        return normalized

    @field_validator("warnings")
    @classmethod
    def validate_warnings(cls, warnings: list[str]) -> list[str]:
        if any(not warning.strip() for warning in warnings):
            raise ValueError("warnings cannot contain empty messages")
        return warnings

    @model_validator(mode="after")
    def validate_candidate_bounds(self) -> "ProjectState":
        for candidate in self.candidates:
            if candidate.end > self.source.duration_seconds:
                raise ValueError(f"candidate {candidate.id} ends after the source video")
        return self


class ProjectSummary(BaseModel):
    """Safe, compact local project-home data; never exposes source internals."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]{12}$")
    display_name: str = Field(min_length=1, max_length=100)
    source_name: str = Field(min_length=1, max_length=255)
    created_at: datetime
    updated_at: datetime
    status: ProjectStatus
    candidate_count: int = Field(ge=0)
    kept_candidate_count: int = Field(ge=0)
    editorial_candidate_count: int = Field(ge=0)


class ProjectRenameInput(BaseModel):
    """A local display-name change; source metadata remains immutable."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("project name cannot be blank")
        return normalized


class ProjectDeleteInput(BaseModel):
    """Explicit confirmation for deleting one resolved local project."""

    model_config = ConfigDict(extra="forbid")

    confirmed: bool
