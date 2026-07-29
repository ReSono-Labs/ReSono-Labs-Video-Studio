# Scope

This document is the separate, authoritative source of truth for the goal and scope. Every implementation phase must return to this document before it starts and after it ends.

## Goal

Build a simple personal tool that helps one non-editor turn each supported video into a source-supported set of polished short vertical videos, then improve selected videos through a separate human-guided editorial phase. The result may be intended for a website, social channel, product or process demonstration, teaching, support, sales enablement, an internal update, or another user-named destination. The roughly six-minute real source is the acceptance fixture, not a product limit.

The tool must use AI to identify promising, self-contained moments and propose editorial improvements, but the user remains in control. Nothing is published automatically. The user previews candidates, records timestamped revision notes, decides which clips may enter editorial review, approves any revised preview, and exports only approved clips.

The user explicitly approved an expansion on 2026-07-23: Gemini must become a bounded creative-director agent for the editorial phase. It may reason over the selected clip, the durable local project record, the user’s audience/goal/brand brief, and a user-enabled current-web research pass. It may call a narrowly defined local editing-tool surface to create reviewable drafts. It must never receive arbitrary shell, desktop, filesystem, social-account, or publishing control.

The user explicitly approved a workflow correction on 2026-07-27. Before analysis, the project must offer a short, saved Gemini planning conversation that asks only for information needed to reach the user's outcome. It must accept “I don't know,” recommend a sensible direction from a small research-backed outcome library, and never require a fixed interview length. The resulting local strategy brief must guide clip selection and later creative direction. A project has one shared direction by default, optional per-clip overrides, one sequential `Create drafts` action, clip-specific progress, and a clear results overview. This correction simplifies the interface around the existing validated Gemini, local-render, review, and export pipeline; it does not replace or bypass that pipeline.

The user explicitly corrected that planning gate on 2026-07-28 after a source analysis completed before the planning conversation was ready and returned no candidate moments. `Analyze source video` must remain disabled until the persisted interview record is marked ready, and the server must independently reject a premature analysis request. Readiness is determined by the saved adaptive conversation, not by a fixed number of turns or a required answer format; “I don't know” remains valid and Gemini may mark the brief ready after the smallest useful exchange.

The user explicitly approved failed-draft resolution on 2026-07-28. When a narration draft fails a deterministic local gate, `Review & export` must offer a clip-specific resolution action in the same place and interaction pattern as the existing post-draft `Make edits` flow. It must not send the user back to draft setup or silently restart from an empty plan. The action sends Gemini the saved brief and creative direction, bounded source-video context, rejected complete plan, exact local failure and measurements, and unchanged validation rules; Gemini returns a complete replacement plan that is revalidated and directly checked against the bounded source before a new draft is saved. The failed attempt and learning record remain durable. A provider interruption leaves the same resolution action retryable.

The user explicitly approved progress tracking for that resolution flow on 2026-07-28. While it runs, the existing project header must show the current durable milestone—Gemini resolution, replacement validation, narration generation, or local preview rendering—instead of labeling the entire operation `Rendering locally`. The milestone must survive refresh through the existing local active-operation record and must not add another process, page, queue, or provider action.

The user explicitly corrected the finished-output action on 2026-07-28. Because approved exports already exist in the application's local output directory, the generated-draft detail must present one large `Open finished video folder` action instead of an understated browser download link. The user-triggered server action may open only that project's fixed local output directory through the operating system; it accepts no caller-supplied path and performs no publishing, upload, file mutation, or automatic launch.

The user explicitly approved local project rename and deletion on 2026-07-28. The project home may expose one compact secondary menu per saved project, containing `Rename` and `Delete project`; it must not scatter management buttons across the work views or add search, filtering, bulk actions, or a dashboard. Rename changes only a validated local display name and never changes the preserved source filename or bytes. Delete requires an explicit browser confirmation, is rejected while local work is active, accepts no path, and removes only that project's validated local work directory and matching local output directory.

The default presentation is `Assisted`: Gemini guides a non-creative user in plain language and the interface shows only the next useful action. A project may explicitly switch to `Advanced` to reveal precise direction, voice, research, timing, and visual-only controls for an experienced user or agency. Gemini may suggest that switch when the user's instructions show production expertise, but it must not change modes without the user choosing it. Both modes use the same validated backend and quality requirements.

The user explicitly approved the complete workflow cleanup on 2026-07-27, including planning-time web research and TTS voice controls. Planning may use Gemini Google Search and URL Context only when the user enables research or supplies/asks to inspect a public URL. Returned citations are saved locally with the plan. Assisted mode may recommend one allow-listed built-in voice; Advanced mode may let the user select an allow-listed voice and delivery direction. Voice cloning, arbitrary uploaded voices, automatic narration, uncited current-web claims, and open-ended provider tools remain prohibited.

The same approval requires truthful durable progress. One `Analyze this video` action must orchestrate the existing local transcription, Gemini selection, boundary correction, framing, and preview stages without asking the user to restart each completed stage manually. A local active-operation record and sequential draft queue must survive browser refresh and temporary polling failure. This is local JSON job state inside the one application process, not a new queue service or parallel worker system.

The user explicitly approved public-repository preparation on 2026-07-27. This permits repository-only release hygiene: exclude credentials, local projects, source media, generated artifacts, caches, and machine-specific files; sanitize private development identifiers from public documentation; document a reproducible local setup and honest implementation status; record required third-party asset attribution; verify the exact prospective first-commit file set; and test from a clean copy. The user then selected a noncommercial project license on 2026-07-27; the repository uses the standard PolyForm Noncommercial License 1.0.0. This does not authorize a GitHub push, remote creation, hosted deployment, CI service, Docker, new runtime dependency, application behavior change, or a later license change without the user.

The user explicitly approved a product-label correction on 2026-07-27. The product name is `ReSono Labs Video Studio`. Current user-facing labels, active AI instructions, and current product documentation must describe an agnostic AI-assisted video-production workflow rather than a social-video platform. Social videos remain one supported outcome, not the product identity or default assumption. The existing `resono_clipper` Python package name and truthful historical progress records may remain internal to avoid an unrelated, risky code/package migration.

The user explicitly authorized the initial GitHub publication on 2026-07-27 by supplying `git@github.com:ReSono-Labs/ReSono-Labs-Video-Studio.git` and instructing that the repository be clean and the API key not be uploaded. This permits one initial commit, configuring that exact remote, and pushing only the already-audited public file set after a final credential/private-data scan and test pass. It does not authorize tracking `.env`, local projects or media, adding CI/release infrastructure, changing repository visibility, creating releases, or publishing any later unreviewed change.

The user explicitly removed the source-video minimum duration on 2026-07-27. Any readable supported video with a positive duration may enter the workflow, up to the existing 30-minute maximum. The interface and intake validator must not describe or enforce a one-minute floor. This correction changes source eligibility only; the remaining excerpt and narration duration contracts must be corrected separately and consistently before the product can be described as duration-agnostic end to end.

The user approved the duration-agnostic Gemini correction on 2026-07-28 under `GROUNDING-BASELINE.md` candidate `GB-DA-001-v0.2`. A selected or revised output may be any positive contiguous interval contained in its preserved source; no universal 20–60-second output rule or approximately 40-second narration format remains part of the target product contract. Gemini chooses an evidence-supported duration from the saved goal, destination, and complete source thought or visual sequence. Local code validates containment, ordering, continuity, evidence, and exact timebase rather than imposing a global duration target.

Gemini remains the only synthetic voice producer. Narration uses a variable ordered set of semantic speech and explicit intentional-silence intervals mapped in candidate-relative time. Local code may use the existing Faster Whisper dependency to align the finished Gemini audio for optional exact word-level captions, but it must not replace, resynthesize, restyle, or alter Gemini's voice. Provider requests, screenshot windows, retries, and subprocess timeouts remain bounded safety units; their limits must scale or paginate and must never truncate or reject an otherwise valid complete output.

## Mandatory AI Ingestion and Clip-Decision Workflow

This workflow is the core of version 1. It is planned implementation, not an optional enhancement after a video uploader is finished.

```text
selected local video
  → local working copy and validation
  → local speech check and, when speech exists, word-timestamp transcription
  → reduced analysis copy plus either its transcript or an explicit visual-only notice sent to Gemini
  → Gemini returns video-specific candidate moments, reasons, and score dimensions
  → local boundary correction uses actual words when available, otherwise validates Gemini visual timestamps
  → local scene/framing/caption/rendering creates reviewable vertical previews
  → user reviews original and candidate, saves timestamped notes, and explicitly submits a clip for editorial review
  → local extraction of a compact source-frame manifest: real frame image, candidate/source time, and stable section key for each meaningful visual change
  → bounded ordered windows from the complete frame manifest plus the local revision ledger sent to Gemini for the creative-director pass; the full candidate video is not uploaded for this planning pass
  → Gemini reasons as creative director, optionally grounds current audience/platform strategy with Google Search, and returns source-bound, frame-labelled semantic speech or intentional-silence intervals covering each logical visual part
  → a deterministic pre-render gate either accepts that plan or continues the same active Gemini planning session with the exact failure; Gemini explains the miss, writes a better upfront instruction, and returns a complete corrected plan; the local learning record is saved
  → the local tool loop validates and executes only the treatment’s permitted actions: contiguous timing, framing, animated-text composition, source-audio mix, and optional Gemini TTS narration
  → optional single visual review: local extraction of matching rendered-frame samples; Gemini compares each frame-labelled treatment section to those actual output images, saves an explainable critique, and stops
  → user approves revised preview and controls final export
  → optional destination-specific research produces drafts for manual use
```

The model’s candidate moments must be derived from the actual source video, its audio, its transcript, and the user’s request. The application must not use fixed clip timestamps, a predetermined sequence of clips, or a claim that a generic upload alone is AI clip selection.

## Primary User Story

> I open a simple local project home, start a new video or return to a saved one, explain where the short videos will be used and what they should accomplish, let Gemini ask only what will improve the result, analyze the source once, review its suggested clips, create drafts from one shared direction, and find every finished draft and approved export in one results view without needing video-editing skills.

## Required User Flow

The interface must make the two user decisions visibly separate. It must never place every control for every stage on one long page without a clear next action.

```text
Project home
  start a new video / reopen one saved local project
  ↓
Plan the outcome
  saved Gemini conversation
  → answer only what is useful / ask Gemini to recommend
  → analyze after the saved plan is marked ready
  ↓
Phase 1 — Analyze and review suggestions
  one suggested short at a time
  → Keep / Skip / optional timing adjustment
  → clear selected-count summary
  → Continue to Phase 2

Phase 2 — Direct and create
  one shared project direction by default
  → optional per-clip overrides
  → one Create drafts action processes kept clips sequentially
  → results overview shows each clip's own state and next action
  → a failed draft is resolved from this results overview with its saved issue and context, without returning to setup
  → request a precise change only after reviewing a draft
  → approve a reviewed draft before final export
```

The Phase 1 export is only an export of the current selected source excerpt. It must be labelled as such and must never be presented as an AI-improved or finished social edit. Phase 2 is where the user specifies the desired treatment, including a source-supported on-screen hook/overlay and cleanup of existing audio. It does not permit synthetic voice, generated music, invented spoken captions, B-roll, or arbitrary effects.

## Version 1 Inputs

- One local video at a time
- MP4, MOV, or MKV container readable by the installed FFmpeg
- Acceptance fixture: approximately six minutes
- Supported duration: greater than zero and no more than 30 minutes; there is no product minimum
- Primarily English spoken content, plus silent or no-audio visual recordings
- A short optional starting goal, followed by a saved adaptive Gemini interview that can recommend an outcome when the user is unsure
- An optional editorial brief: audience, business goal, platforms, brand voice, call to action, approved/forbidden claims, website or reference URLs, and an audio policy
- An explicit planning-research choice; supplying or asking to inspect a public URL permits URL Context for that planning turn, while a separate current-web request permits Google Search
- Saved timestamped review notes anchored to the original source timeline or a candidate timeline
- A Gemini API key supplied through an environment variable

## Version 1 Outputs

- As many strong, non-duplicative candidate clips as the source and saved strategy reasonably support; there is no fixed product target or six-clip cap
- Candidate duration guidance chosen from the saved outcome, destination, source material, and complete-thought boundaries rather than one universal 20–60-second target
- Low-resolution 9:16 preview for each candidate
- Full-resolution 1080×1920 H.264 MP4 for each approved candidate
- Burned-in readable captions when spoken words exist
- Normalized AAC audio when the source has audio; no invented or replacement audio when it does not
- A local `project.json` containing analysis, decisions, and output paths
- A versioned local revision ledger, with user notes, validated Gemini revision plans, source-time boundaries, generated artifacts, model identifiers, and actual provider-usage fields when returned
- One or more user-reviewable creative treatments for a selected clip, each with its source evidence, research citations when used, rationale, and local artifact paths
- Optional natural Gemini TTS narration generated from a user-reviewable, source-grounded script; the narration may be mixed with ducked source audio or stand alone for a silent source
- A user-approved editorial preview that may refine one contiguous clip boundary, improve the existing audio track, use the approved narration, and apply a bounded visual treatment
- Manual-use drafts for selected destinations, with dated research citations whenever web grounding was used

The system may return one candidate, many candidates, or none. It must say why when no complete useful moment is supported instead of filling a quota or inventing content.

## In Scope

- Local web interface bound to localhost
- One small local project home that clearly separates `New video` from resuming a saved local project; it shows only project name, last activity, simple status, and an open action
- Compact single-project rename and confirmed-delete actions on the project home; deletion removes only that project's local work/output directories and is unavailable while work is active
- A saved, local Gemini planning interview before analysis, with one question at a time, a visible current brief, a readiness-gated analysis action, and useful recommendations when the user is unsure
- Source-aware planning context that tells Gemini the application will analyze the already-uploaded video, along with its filename, duration, audio/speech state, goal, and current workflow stage
- Optional planning-time Gemini Google Search and URL Context with locally saved citations and a visible research disclosure
- A project-level `Assisted`/`Advanced` presentation choice; assisted is the default, advanced controls stay logically hidden until explicitly enabled, and changing presentation does not change saved media or bypass validation
- A small research-backed outcome library covering teaching/how-to, product or process demonstration, proof/customer story, thought leadership, promotion/conversion, announcement/update, and engagement/storytelling; industry context adapts those structures instead of adding separate screens
- Local source-video intake and validation
- Local transcription with word-level timestamps
- Visual-only processing when a source has no audio or no usable speech
- Gemini multimodal analysis of the source video and transcript
- Explainable candidate scoring
- Deterministic boundary correction using actual word timings
- Scene detection
- Stable single-subject vertical reframing
- Safe blurred-background fit when tracking or cropping would be unreliable
- One fixed caption style with active-word emphasis
- Audio loudness normalization when an audio track exists
- A fixed quality audio-cleanup pass for existing source audio; no generated replacement audio
- Preview generation
- Keep, Reject, and Pending candidate states
- Small numeric start/end adjustments
- One local review workspace that shows the original source and selected candidate together
- Timestamped, persisted user notes and a bounded “Resolve issues” AI review action
- Gemini structured editorial plans derived from the candidate, the smallest relevant source-time context, the editorial brief, and the local revision ledger
- Validated revision of one contiguous candidate range, targeted preview regeneration, and revision lineage
- One fixed on-screen editorial overlay treatment for source-supported hook/CTA text; no arbitrary effect library
- A local, bounded Gemini creative-director loop with an explicit action registry, structured tool input/output, persisted tool log, fixed maximum turns, and no arbitrary command execution
- Optional user-enabled Google Search grounding for current audience/platform research; source facts and product claims still require source-video evidence or approved claims
- A local video composition worker that executes only approved, versioned treatments. The initial natural-narration work uses FFmpeg; a later isolated Remotion composition worker may render the approved dynamic-text templates without changing the simple vanilla web interface.
- User-reviewable natural Gemini TTS narration: an AI-written source-grounded script, selectable delivery style/voice, local WAV artifact, local narrated preview, and explicit approval for final export
- A small allow-list of built-in Gemini TTS voices: Assisted may recommend one; Advanced may select a voice and bounded delivery direction; neither mode permits cloning or uploaded voices
- A user-approved duration-agnostic timed narration-and-caption treatment: Gemini visually inspects bounded ordered windows covering the complete selected clip, maps each semantic speech segment and any chosen on-screen caption treatment to the corresponding visible source interval, and the local renderer creates a separate reviewable version. Gemini may choose no overlay, a phrase while spoken, a word-by-word sequence only when validated local alignment exists, or a phrase held through that segment's measured audio. The timeline must explicitly cover the candidate from opening to closing with speech or recorded, visually justified silence; unplanned uncovered gaps are invalid regardless of length.
- Bounded semantic Gemini TTS chunks assembled locally into one complete candidate-length track. Request and retry ceilings apply per validated work unit or scale with the number of units; they are safety controls, not final-output duration limits.
- A complete local visual manifest that may contain as many meaningful sections as the candidate requires, exposed to Gemini through bounded ordered windows with deterministic continuity and aggregation checks rather than one globally capped screenshot list.
- A bounded active-session planning correction loop before rendering: when a local plan or measured TTS pacing gate rejects a Gemini plan, the same Gemini interaction receives the exact failure and must return a concise explanation, one reusable better upfront instruction, and a complete revised plan. The local record preserves the initial prompt, rejected plan, gate failure, lesson, and revision without saving provider session IDs or private reasoning. It is capped at two corrections per user-started narration draft.
- A frame-indexed treatment manifest for timed narration: each AI-planned section has a stable key, source/candidate time range, real source-frame sample paths, and a concise visible-action label. The same keys and time ranges drive render-frame extraction and quality review.
- An optional, image-based, auditable single visual review for a rendered editorial draft: Gemini reviews representative screenshots extracted locally from the actual rendered video, never the full video itself, and returns one structured A–F visual-quality assessment with timestamped/frame evidence. It names visible failures, suggests a next correction, and records the reusable prompt instruction that would have prevented that failure. The review always stops after that one critique; it never retries, regenerates, renders, exports, or creates another draft.
- Platform-specific post-copy drafts with citations, dates, and manual approval
- Exact provider-usage values returned by Gemini recorded per call for the current project only
- Full-resolution rendering of approved clips
- Local project state, logs, and resumable completed stages
- One durable local active-operation record with operation ID, stage, milestone, start/heartbeat timestamps, progress counts, candidate ID when relevant, and safe retry/provider-failure details
- One durable local sequential draft queue owned by the server-side project record; browser polling displays it but is never its sole owner
- Clear errors and retry controls
- A focused, plain-language review flow, one shared project direction with optional per-clip overrides, sequential draft creation, clip-specific statuses, and a results-first resume destination
- Automated tests and one real six-minute acceptance run
- Public-repository release hygiene: secret/private-artifact exclusion, public-safe documentation, third-party attribution for bundled assets, exact first-commit review, and clean-copy verification

## Explicitly Out of Scope

These items must not be implemented in version 1:

- Multiple users, accounts, authentication, roles, or permissions
- Hosted or remote web deployment
- A mobile application
- React, Vue, Svelte, or another frontend framework
- PostgreSQL, MySQL, SQLite, or another database
- Redis, Celery, BullMQ, Kafka, or any job queue
- Docker or Kubernetes as a requirement
- Cloud object storage
- An unbounded MCP server, unrestricted agent-control server, arbitrary local shell tool, or desktop-control agent
- Social-media login, scheduling, automatic publishing, or direct social-platform analytics ingestion
- Analytics dashboards or social-performance ingestion
- Billing, subscriptions, quotas, or cross-project usage analytics; this does not prohibit recording exact per-call provider usage returned for the current local project
- A full editing timeline, multi-track compositor, drag-and-drop editor, or arbitrary cut list
- An arbitrary effects marketplace, unlimited templates, or a full timeline editor. The agent may select only from a small named treatment library that is documented, source-safe, and locally rendered.
- AI-generated B-roll, stock-footage search, memes, avatars, or synthetic presenters
- Generated background music, voice cloning, celebrity/third-party voice imitation, or automatic voice narration without an explicit user action and preview
- Generating fake images merely to evaluate an edit. The quality loop must inspect the real rendered video and locally extracted frames; future generated visual assets would require their own explicit scope change.
- Invented spoken captions or altered factual claims. A Gemini TTS narration is allowed only when the user reviews its exact script, it is evidence-bound, and it is visibly labelled as narration rather than a transcript.
- Collaboration, comments, review links, shared workspaces, a project-management dashboard, project search, filtering, tags, or bulk project actions; the approved compact single-project rename/delete menu is not a bulk-management surface
- A trained proprietary virality model
- A fake or uncalibrated “viral percentage”
- General-purpose support for every video genre and language
- A long questionnaire, required chat turn count, fixed candidate quota, or a separate form for every industry
- Guaranteed active-speaker switching for complex multi-person panels
- Automatic GitHub repository creation or an unreviewed later push, release automation, CI infrastructure, hosted deployment, or changing the project license without the user

Out-of-scope ideas may be recorded in `PROGRESS.md`. They may not be implemented without explicit user approval and a scope revision.

## Fixed Simplicity Constraints

1. One Python process serves the local UI and runs work.
2. Only one analysis or rendering operation runs at a time. This is a reliability constraint, not a one-video-ever limit: the user may create and process any number of separate local projects sequentially.
3. The frontend is one vanilla HTML page plus CSS and JavaScript. Its initial view is a small local project home; selecting a project swaps to the focused work view without a frontend framework or a second application.
4. State is stored in files under a local work directory.
5. The original selected video is never modified or overwritten.
6. Full-resolution files are rendered only for approved candidates.
7. There is one caption typography treatment and two framing modes: stable tracked crop or safe blurred fit. Gemini may choose the documented timing/choreography for a source-grounded caption phrase; it cannot invent arbitrary visual effects or code.
8. The editorial phase uses a simple timestamped-note list, not a timeline editor. Gemini can direct a fixed local tool registry through structured function calls; it never receives raw FFmpeg arguments, a shell, the desktop, or filesystem paths.
9. No infrastructure is added for hypothetical future users.
10. The planning interview is a readiness gate for the first source analysis, but it has no fixed turn count or required answer format. It asks one useful question at a time, accepts uncertainty, and stores its transcript and structured brief locally. Gemini remote chat state is not durable project memory.
11. Draft creation remains one operation at a time. A project-level action may process several kept clips only by running the existing candidate workflow sequentially.

## Explainable Selection Standard

Each candidate is scored from 0–5 on:

- `hook`: Does the opening earn attention quickly?
- `self_contained`: Does it make sense without preceding context?
- `value`: Is there a useful, surprising, entertaining, or meaningful payoff?
- `ending`: Does it finish a complete thought naturally?
- `energy`: Is the delivery engaging enough for a short clip?
- `visual_interest`: Is there useful visual activity or a presentable speaker?
- `request_fit`: Does it match the user’s stated topic or audience?

The displayed overall score is the arithmetic mean of these dimensions. It is a selection aid, not a prediction of views or virality.

When the request field is empty, `request_fit` means suitability for the default request: “Find the strongest self-contained moments for a clear, useful short video.”

## Editorial and Research Integrity Standard

“Top tier” in this project means a grounded, reviewable, reliable workflow—not a promise of views or a pile of automatic effects.

- Gemini is the creative director. It receives only the smallest relevant video context, the current candidate/revision record, explicit user notes, and the editorial brief. A user-enabled research pass may also give it Google Search grounding. It makes structured tool requests; it does not edit local files or execute commands directly.
- The local editor executes only the allow-listed actions: inspect bounded media facts, create a local treatment draft, render a named composition, inspect a generated preview, and create an approved final export. FFmpeg is the initial renderer; dynamic-text templates may later be rendered by an isolated local Remotion worker. The UI remains vanilla JavaScript.
- Narration is an optional, separate user decision. Gemini first produces a concise, evidence-bound script and delivery direction. The application presents it, generates a natural TTS audio draft with the selected Gemini voice, mixes it locally, and waits for user approval. It never clones a person’s voice, silently invents a spoken transcript, or adds music.
- A visual review is evidence-driven rather than a blind retry. Gemini receives selected screenshots extracted from the actual rendered preview, never the full preview video, then returns only one explainable rubric grade, timestamped defects, corrective intent, and an improved reusable instruction. The requested review stops there: it must not expose or persist private thought content, retry, regenerate, render, export, or create another draft. “A” means every defined visual criterion passed with no critical defect; it is a review recommendation, never automatic publication or automatic final export. Local deterministic checks—not image inspection—remain responsible for audio duration, complete semantic timeline coverage, and media validity.
- Every AI-generated overlay or post claim must carry source evidence: a transcript range when speech exists, or a source-video time range when visual-only. Gemini chooses only within the documented caption choreography contract; the local renderer validates and executes its exact audio-bound timing. The user sees and approves it before final export.
- For visual-only clips, “captions” remain absent. A source-supported editorial overlay is distinct from spoken captions and must never pretend that unsaid words were spoken.
- Trend/industry research is a user-enabled, dated planning aid. Gemini uses Google Search grounding and records returned citations/query metadata. It can recommend hooks, formats, narration delivery, and post copy; it cannot guarantee views, declare a clip viral, or claim access to a platform algorithm.
- Distribution drafts are manual-use aids only. The tool never signs in to, schedules, or publishes to an external platform.

## Privacy Boundary

- Source and rendered files remain local by default.
- Clicking Generate creates a reduced analysis copy and may upload that copy to Gemini for multimodal analysis.
- Clicking “Resolve issues” or “Generate distribution package” must separately disclose its exact Gemini upload: only a candidate proxy or the smallest bounded original-context proxy needed by the submitted notes, never the full original by default.
- The interface must clearly state this before the first upload.
- The Gemini API key is read from `GEMINI_API_KEY`.
- Secrets must never be stored in `project.json`, browser storage, or logs.
- No upload occurs merely by selecting or previewing a file.
- The application must request deletion of the remote Gemini file immediately after analysis, including after a failed analysis when a remote file was created.
- Gemini File API uploads are not the project memory. The local revision ledger is the durable source of truth; the app must not rely on a remote file, remote interaction state, or a File Search store to reproduce an editorial decision days or weeks later.
- The revision ledger stores structured user notes, sanitized prompts/outputs, source hashes, edit-plan evidence, artifact paths, and provider-usage values when supplied. It never stores API keys, provider thought content, or remote file identifiers after deletion.
- Optional web-grounded research stores its returned citations, source titles, and date locally. It is never run merely because a clip was selected; the user chooses it as part of the editorial brief.
- The interface must not promise provider-side privacy beyond the configured Gemini account terms or guarantee deletion when the provider API reports a failure.

## Definition of Success

Version 1 succeeds when the user can complete the primary user story on a real six-minute source video and obtain at least one publishable vertical clip without using an external video editor.

Public-release preparation succeeds when the prospective first commit contains only source, tests, public-safe documentation, credential-free configuration examples, and required redistributable assets; a clean copy passes the documented checks without relying on private work data or machine-specific paths; the selected noncommercial license is included and accurately described; and any unresolved publication decision is explicitly reported rather than guessed.

“Publishable” means:

- The chosen excerpt is coherent and starts and ends cleanly.
- When speech exists, speech is understandable/normalized and captions are readable/substantially synchronized.
- When the source is silent, the output remains silent and carries no invented spoken captions.
- Important visible content is not accidentally cropped out.
- Camera movement does not visibly jitter or jump without a scene change.
- The file plays correctly as a 1080×1920 MP4.
- The application did not alter the source video.
- The user can review and revise a candidate using saved timestamped notes, and a rerun weeks later reconstructs its context from the local source plus revision ledger rather than assuming Gemini remembers it.
- Any social-post recommendation is source-grounded and cited when based on current web research, while making no promise of reach, views, or virality.

## Anti-Drift Questions

Before implementing anything, answer:

1. Which in-scope requirement needs this?
2. Which current phase and subtask authorizes it?
3. Is it prohibited by an explicit non-goal?
4. Can it be done with an existing dependency or a simpler direct function?
5. Does it help the primary user story for one six-minute video now?

If these answers do not clearly justify the work, do not implement it.

## Scope Change Control

A scope change requires all of the following:

1. The user explicitly approves the change.
2. `SCOPE.md` is updated first.
3. `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `ACCEPTANCE.md` are updated if affected.
4. The change and reason are recorded in `PROGRESS.md`.

Convenience, technical enthusiasm, or possible future usefulness is not approval.
