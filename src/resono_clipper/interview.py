"""Saved, stateless Gemini planning interview for one local video project."""

from __future__ import annotations

import os
import ipaddress
from pathlib import Path
import re
from typing import Callable, Protocol
from urllib.parse import urlparse

from pydantic import ValidationError

from .models import (
    EditorialBrief,
    InterviewDocument,
    InterviewMessage,
    InterviewModeInput,
    InterviewPlanUpdate,
    InterviewRole,
    PlanningCitation,
    PlanningResearchRecord,
    PresentationMode,
    ProjectState,
    Stage,
    StrategyBrief,
    TranscriptDocument,
    utc_now,
)
from .projects import ProjectStore, write_json_atomic


class InterviewError(RuntimeError):
    """Safe planning-interview error for the local interface."""


class InterviewClient(Protocol):
    def respond(
        self,
        prompt: str,
        *,
        use_url_context: bool,
        use_google_search: bool,
    ) -> "InterviewReply":
        """Return a natural reply plus optional validated local bookkeeping."""

    def extract(self, prompt: str) -> InterviewPlanUpdate:
        """Reconcile a saved natural conversation into the strict current brief."""


class InterviewReply:
    """Natural conversation never depends on the optional structured update."""

    def __init__(
        self,
        message: str,
        update: InterviewPlanUpdate | None = None,
        *,
        citations: tuple[PlanningCitation, ...] = (),
        research_queries: tuple[str, ...] = (),
        tools: tuple[str, ...] = (),
    ) -> None:
        self.message = message
        self.update = update
        self.citations = citations
        self.research_queries = research_queries
        self.tools = tools


OUTCOME_GUIDANCE = """
Use these outcome families as adaptable patterns, never rigid templates:
- teach: clear learning promise → ordered explanation or steps → recap/next action.
- demonstrate: viewer problem/use case → visible workflow or product → evidence-backed benefit → next action.
- proof: situation → action → source-supported result → invitation; never invent a result.
- thought_leadership: clear point of view → reason/evidence → implication → discussion prompt.
- promote: relevant problem/hook → differentiated benefit → proof → one clear call to action.
- announce: what changed → why it matters → who it affects → what to do next.
- engage: curiosity, tension, or relatable setup → progression → payoff → natural conversation prompt.

Current platform guidance used to form these recommendations:
- TikTok: make the proposition clear early, use a hook/body/close, vertical framing, safe zones, audio, and useful text.
- YouTube: choose length for the content, compare like formats, and learn from intros, dips, and spikes in retention.
- Instagram/Facebook Reels: vertical 9:16, audio, and key messages inside safe zones.
- LinkedIn: front-load the important point, design for sound-off, and adapt structure to awareness, proof, demo, or event goals.
- W3C: synchronize captions and include meaningful spoken and non-speech information needed for understanding.
These are guidance, not promises of reach or a claim to know a platform algorithm.
""".strip()

SOURCE_LINKS = """
Reference set reviewed 2026-07-27:
https://ads.tiktok.com/help/article/creative-best-practices
https://support.google.com/youtube/answer/9314415
https://support.google.com/youtube/answer/12942217
https://www.facebook.com/business/ads/facebook-instagram-reels-ads
https://www.linkedin.com/business/marketing/blog/linkedin-ads/your-one-stop-shop-for-linkedin-video-ad-tips
https://www.w3.org/WAI/perspective-videos/captions/
""".strip()


class GeminiInterviewClient:
    def __init__(
        self,
        api_key: str,
        model_name: str,
        client_factory: Callable[..., object] | None = None,
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client_factory = client_factory

    def respond(
        self,
        prompt: str,
        *,
        use_url_context: bool,
        use_google_search: bool,
    ) -> InterviewReply:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise InterviewError("The Gemini client package is unavailable. Re-run run.sh and retry.") from error
            factory = genai.Client
        try:
            client = factory(api_key=self._api_key)
            options: dict[str, object] = {
                "model": self._model_name,
                "input": prompt,
                "store": False,
            }
            tools: list[dict[str, str]] = []
            tool_names: list[str] = []
            if use_url_context:
                tools.append({"type": "url_context"})
                tool_names.append("url_context")
            if use_google_search:
                tools.append({"type": "google_search"})
                tool_names.append("google_search")
            if tools:
                options["tools"] = tools
            interaction = client.interactions.create(**options)
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise InterviewError("Gemini did not return usable planning guidance. Try again.")
            parsed = _parse_interview_reply(raw_text)
            parsed.citations = tuple(_research_citations(interaction))
            parsed.research_queries = tuple(_research_queries(interaction))
            parsed.tools = tuple(tool_names)
            return parsed
        except InterviewError:
            raise
        except Exception as error:
            detail = str(error).casefold()
            if "429" in detail or "quota" in detail or "rate limit" in detail or "too_many_requests" in detail:
                raise InterviewError(
                    "Gemini quota is currently exhausted for this API key. Your message is saved locally; "
                    "check the Gemini rate-limit or billing status, then send it again."
                ) from error
            raise InterviewError("Gemini planning could not be completed. Try again.") from error

    def extract(self, prompt: str) -> InterviewPlanUpdate:
        factory = self._client_factory
        if factory is None:
            try:
                from google import genai
            except ImportError as error:
                raise InterviewError("The Gemini client package is unavailable. Re-run run.sh and retry.") from error
            factory = genai.Client
        try:
            client = factory(api_key=self._api_key)
            interaction = client.interactions.create(
                model=self._model_name,
                input=prompt,
                store=False,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": InterviewPlanUpdate.model_json_schema(),
                },
            )
            raw_text = getattr(interaction, "output_text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                raise InterviewError("The conversation was saved, but the current plan could not be refreshed.")
            return InterviewPlanUpdate.model_validate_json(raw_text)
        except InterviewError:
            raise
        except ValidationError as error:
            raise InterviewError("The conversation was saved, but the current plan could not be refreshed.") from error
        except Exception as error:
            raise InterviewError("The conversation was saved, but the current plan could not be refreshed.") from error


class InterviewService:
    """Own the small local transcript and synchronize its brief into existing context."""

    def __init__(
        self,
        store: ProjectStore,
        model_name: str,
        client_factory: Callable[[str, str], InterviewClient] | None = None,
    ) -> None:
        self._store = store
        self._model_name = model_name
        self._client_factory = client_factory or (
            lambda api_key, model_name: GeminiInterviewClient(api_key, model_name)
        )

    def path(self, project_id: str) -> Path:
        return self._store.project_dir(project_id) / "editorial" / "interview.json"

    def load(self, project_id: str) -> InterviewDocument:
        project = self._store.load(project_id)
        path = self.path(project_id)
        if path.exists():
            try:
                return InterviewDocument.model_validate_json(path.read_text(encoding="utf-8"))
            except (OSError, ValidationError) as error:
                raise InterviewError("The saved planning conversation is invalid.") from error
        starting_goal = project.request.description.strip()
        intro = (
            f"Your uploaded video “{project.source.original_name}” is saved locally and ready for planning. "
            "Tell me what the finished videos should accomplish. If you are not sure, say “I don't know” "
            "and I’ll recommend a direction before the app analyzes the source."
        )
        if starting_goal:
            intro = (
                f"Your uploaded video “{project.source.original_name}” is saved locally. "
                f"I have your starting goal: “{starting_goal}” "
                "I’ll ask only what is still useful. Who should this reach, or should I recommend an audience?"
            )
        document = InterviewDocument(
            messages=[InterviewMessage(role=InterviewRole.ASSISTANT, text=intro)]
        )
        self._save(project_id, document)
        return document

    def set_mode(self, project_id: str, mode_input: InterviewModeInput) -> InterviewDocument:
        document = self.load(project_id)
        document.mode = mode_input.mode
        document.updated_at = utc_now()
        self._save(project_id, document)
        return document

    def respond(
        self,
        project_id: str,
        message: str,
        *,
        use_web_research: bool = False,
    ) -> InterviewDocument:
        document = self.load(project_id)
        normalized_message = message.strip()
        retrying_unsatisfied_turn = (
            bool(document.messages)
            and document.messages[-1].role is InterviewRole.USER
            and document.messages[-1].text == normalized_message
        )
        if not retrying_unsatisfied_turn:
            document.messages.append(InterviewMessage(role=InterviewRole.USER, text=normalized_message))
        document.updated_at = utc_now()
        self._save(project_id, document)

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise InterviewError("Set GEMINI_API_KEY before asking Gemini for planning help.")
        project = self._store.load(project_id)
        client = self._client_factory(api_key, self._model_name)
        supplied_urls = _public_urls(normalized_message)
        use_google_search = use_web_research or _explicit_search_requested(normalized_message)
        result = client.respond(
            _build_prompt(
                project,
                document,
                project_dir=self._store.project_dir(project_id),
                supplied_urls=supplied_urls,
                use_web_research=use_google_search,
            ),
            use_url_context=bool(supplied_urls),
            use_google_search=use_google_search,
        )
        document.messages.append(InterviewMessage(role=InterviewRole.ASSISTANT, text=result.message))
        update = result.update
        if update is None:
            extractor = getattr(client, "extract", None)
            if callable(extractor):
                try:
                    update = extractor(_build_extraction_prompt(project, document))
                except InterviewError:
                    update = None
        if update is not None:
            document.ready = update.ready
            document.suggest_advanced = update.suggest_advanced
            document.brief = update.brief
            document.plan_updated_at = utc_now()
            document.plan_update_note = "Current plan updated from this conversation."
        else:
            document.plan_update_note = (
                "Conversation saved. The current plan did not change, so Gemini will still receive the saved chat."
            )
        if result.tools:
            document.research.append(
                PlanningResearchRecord(
                    tools=list(result.tools),
                    queries=list(result.research_queries),
                    citations=list(result.citations),
                )
            )
        document.updated_at = utc_now()
        self._save(project_id, document)
        self._synchronize_context(project_id, document)
        return document

    def _save(self, project_id: str, document: InterviewDocument) -> None:
        write_json_atomic(self.path(project_id), document.model_dump(mode="json"))

    def _synchronize_context(self, project_id: str, document: InterviewDocument) -> None:
        project = self._store.load(project_id)
        brief = document.brief
        summary = interview_context(document)
        project.request.strategy_summary = summary
        self._store.save(project)
        brief_path = self._store.project_dir(project_id) / "editorial" / "brief.json"
        if brief_path.exists():
            try:
                editorial = EditorialBrief.model_validate_json(brief_path.read_text(encoding="utf-8"))
            except (OSError, ValidationError):
                return
            editorial.audience = brief.audience
            editorial.business_goal = brief.viewer_outcome
            editorial.platforms = brief.destinations
            editorial.brand_voice = brief.tone
            editorial.call_to_action = brief.call_to_action
            editorial.outcome_type = brief.outcome_type.value if brief.outcome_type else ""
            editorial.strategy_summary = summary
            write_json_atomic(brief_path, editorial.model_dump(mode="json"))


def strategy_summary(brief: StrategyBrief) -> str:
    fields = [
        ("Outcome", brief.outcome_type.value.replace("_", " ") if brief.outcome_type else ""),
        ("Audience", brief.audience),
        ("Industry", brief.industry),
        ("Destinations", ", ".join(brief.destinations)),
        ("Viewer result", brief.viewer_outcome),
        ("Key points", "; ".join(brief.key_points)),
        ("Tone", brief.tone),
        ("Call to action", brief.call_to_action),
        ("Constraints", "; ".join(brief.constraints)),
        ("Recommended structure", " → ".join(brief.recommended_structure)),
        ("Duration guidance", brief.duration_guidance),
    ]
    return "\n".join(f"{name}: {value}" for name, value in fields if value).strip()


def interview_context(document: InterviewDocument) -> str:
    """Bound the durable downstream context while retaining natural answers."""

    brief_text = strategy_summary(document.brief)
    conversation = "\n".join(
        f"{message.role.value}: {message.text}" for message in document.messages[-12:]
    )
    combined = "\n\n".join(
        part
        for part in (
            f"Current structured brief:\n{brief_text}" if brief_text else "",
            f"Saved planning conversation:\n{conversation}" if conversation else "",
        )
        if part
    )
    return combined[-4_000:]


def _build_prompt(
    project: ProjectState,
    document: InterviewDocument,
    *,
    project_dir: Path,
    supplied_urls: tuple[str, ...] = (),
    use_web_research: bool = False,
) -> str:
    transcript = "\n".join(
        f"{message.role.value.upper()}: {message.text}" for message in document.messages[-30:]
    )
    current = strategy_summary(document.brief) or "No structured decisions yet."
    kept_count = len(project.editorial.selected_candidate_ids) if project.editorial else 0
    source_context = _source_context(project, project_dir)
    research_context = (
        "Current-web research is explicitly enabled for this turn."
        if use_web_research
        else "Current-web research is not enabled for this turn."
    )
    if supplied_urls:
        research_context += "\nPublic URL(s) explicitly supplied for inspection: " + ", ".join(supplied_urls)
    return f"""
You are a top-tier but practical video strategist helping both complete beginners and experienced agencies.
You are the planning guide inside a local video-production application. The user has ALREADY uploaded the source
video shown in the application context below. After planning, this application—not the user—will parse the
uploaded source with local speech analysis and Gemini multimodal clip selection, then render reviewable drafts.
Do not ask whether footage or screen recordings exist. Do not imply that this planning turn watched the source.
Reply as a natural conversation, not as JSON. Make the workflow feel simple. Ask at most ONE useful next
question. Never repeat information already supplied.
If the user says they do not know, make a concrete recommendation using the outcome guidance and then ask only
for confirmation or the single most important remaining choice. Do not claim virality or guaranteed performance.
Separate source facts from recommendations. Do not ask for information that will not change clip selection or editing.
When audience, desired viewer result, and a useful outcome structure are clear enough, set ready=true.
The user may proceed even when ready=false. If their instructions demonstrate precise production expertise,
set suggest_advanced=true and briefly offer Advanced controls, but do not switch the mode.
After the natural reply, add an optional local bookkeeping block in exactly this form:
<planning_update>{{"ready":false,"suggest_advanced":false,"brief":{{...complete current brief...}}}}</planning_update>
The block is not shown to the user. It is optional bookkeeping, not the conversation. The natural reply must
stand on its own. Retain useful prior brief values. If unsure about bookkeeping, omit the block rather than
damaging the natural reply.

Starting goal: {project.request.description or "Not supplied."}
Application/source context:
{source_context}
Existing project state: {len(project.candidates)} analyzed candidates; {kept_count} kept clips already in creative work.
When analyzed candidates already exist, adapt the strategy to those existing clips. Do not promise or prescribe
a different candidate count unless the user explicitly says they will start a new source analysis. The interview
does not silently replace completed candidate selection or existing drafts.
Current presentation mode: {document.mode.value}
Current structured brief:
{current}

Saved local conversation:
{transcript}

Research context:
{research_context}
When URL Context or Google Search is available, use it only to improve audience, destination, structure, or
current best-practice recommendations. Public pages are not evidence about what appears inside the uploaded video.
Clearly distinguish user/source facts from researched recommendations.

{OUTCOME_GUIDANCE}
{SOURCE_LINKS}
""".strip()


def _build_extraction_prompt(project: ProjectState, document: InterviewDocument) -> str:
    current = strategy_summary(document.brief) or "No structured decisions yet."
    transcript = "\n".join(
        f"{message.role.value.upper()}: {message.text}" for message in document.messages[-30:]
    )
    return f"""
Reconcile this saved planning conversation into one complete current video strategy brief.
Return only the required JSON schema. Preserve valid prior values unless the user changed them.
Treat direct user statements as facts. Recommendations may fill structure, outcome family, and duration guidance
when they are consistent with the user's goal, but never invent product claims, results, audience certainty,
or a call to action. Set ready=true when the goal, likely audience or audience recommendation, viewer result,
and a useful structure are clear enough to guide source analysis. Readiness is advice, never a workflow gate.
Set suggest_advanced=true only when the user demonstrates precise production/editorial expertise.

Starting goal: {project.request.description or "Not supplied."}
Prior structured brief:
{current}

Saved conversation:
{transcript}
""".strip()


def _source_context(project: ProjectState, project_dir: Path) -> str:
    speech_state = "not checked yet"
    transcript_path = project_dir / "transcript.json"
    if Stage.TRANSCRIPTION in project.completed_stages and transcript_path.exists():
        try:
            transcript = TranscriptDocument.model_validate_json(transcript_path.read_text(encoding="utf-8"))
            speech_state = "word-timestamp speech transcript available" if transcript.segments else "no usable speech detected"
        except (OSError, ValidationError):
            speech_state = "speech check record needs retry"
    stage = project.active_stage.value if project.active_stage is not None else (
        project.completed_stages[-1].value if project.completed_stages else "intake"
    )
    return "\n".join(
        (
            f"- Uploaded source: {project.source.original_name}",
            f"- Duration: {project.source.duration_seconds:.1f} seconds",
            f"- Source audio track: {'present' if project.source.has_audio else 'absent'}",
            f"- Speech state: {speech_state}",
            f"- Current workflow stage: {stage}",
            "- The source remains local during this planning turn; it is analyzed only after the user starts analysis.",
        )
    )


_URL_PATTERN = re.compile(
    r"(?<!@)\b(?:https?://)?(?:[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?\.)+"
    r"[a-z]{2,63}(?:/[^\s<>'\"]*)?",
    flags=re.IGNORECASE,
)


def _public_urls(text: str) -> tuple[str, ...]:
    urls: list[str] = []
    for match in _URL_PATTERN.findall(text):
        candidate = match.rstrip(".,;:!?)]}")
        if not candidate.casefold().startswith(("http://", "https://")):
            candidate = f"https://{candidate}"
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").casefold()
        if not host or host == "localhost" or host.endswith(".localhost"):
            continue
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            continue
        if candidate not in urls:
            urls.append(candidate)
    return tuple(urls[:8])


def _explicit_search_requested(text: str) -> bool:
    normalized = text.casefold()
    return any(
        phrase in normalized
        for phrase in (
            "web search",
            "search the web",
            "google search",
            "look this up",
            "research this",
            "current best practice",
            "current standard",
        )
    )


_PLANNING_UPDATE = re.compile(
    r"<planning_update>\s*(\{.*?\})\s*</planning_update>",
    flags=re.DOTALL | re.IGNORECASE,
)


def _parse_interview_reply(raw_text: str) -> InterviewReply:
    """Accept the conversation even when optional bookkeeping is malformed."""

    raw_text = raw_text.strip()
    match = _PLANNING_UPDATE.search(raw_text)
    marker_index = raw_text.casefold().find("<planning_update")
    visible = (
        raw_text[:marker_index].strip()
        if marker_index >= 0
        else _PLANNING_UPDATE.sub("", raw_text).strip()
    )
    if not visible:
        # If Gemini returned only a malformed/unexpected block, retain the
        # original text rather than turning a formatting issue into a failed turn.
        visible = raw_text
    update: InterviewPlanUpdate | None = None
    if match is not None:
        try:
            update = InterviewPlanUpdate.model_validate_json(match.group(1))
        except ValidationError:
            update = None
    return InterviewReply(message=visible, update=update)


def _research_queries(interaction: object) -> list[str]:
    values: list[str] = []
    for step in _steps(interaction):
        if _value(step, "type") != "google_search_call":
            continue
        arguments = _value(step, "arguments")
        queries = _value(arguments, "queries") if arguments is not None else None
        if isinstance(queries, list):
            values.extend(query.strip() for query in queries if isinstance(query, str) and query.strip())
    return list(dict.fromkeys(values))


def _research_citations(interaction: object) -> list[PlanningCitation]:
    citations: list[PlanningCitation] = []
    seen: set[str] = set()
    for step in _steps(interaction):
        if _value(step, "type") != "model_output":
            continue
        content = _value(step, "content")
        for block in content if isinstance(content, list) else []:
            annotations = _value(block, "annotations")
            for annotation in annotations if isinstance(annotations, list) else []:
                if _value(annotation, "type") != "url_citation":
                    continue
                url = _value(annotation, "url")
                title = _value(annotation, "title")
                if not isinstance(url, str) or url in seen:
                    continue
                try:
                    citation = PlanningCitation(
                        title=title.strip() if isinstance(title, str) and title.strip() else url,
                        url=url,
                    )
                except ValidationError:
                    continue
                citations.append(citation)
                seen.add(url)
    return citations


def _steps(interaction: object) -> list[object]:
    steps = _value(interaction, "steps")
    return list(steps) if isinstance(steps, (list, tuple)) else []


def _value(item: object, key: str) -> object:
    if isinstance(item, dict):
        return item.get(key)
    return getattr(item, key, None)
