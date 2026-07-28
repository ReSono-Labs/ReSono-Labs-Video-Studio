# Workflow Cleanup Plan

Status: **Historical Phase 10D cleanup record — implemented 2026-07-27**

Duration note: statements below describing the fixed four-beat runtime remain historical/current-runtime findings only. The owner-approved `GB-DA-001-v0.2` correction and its dependent governing documents control all new duration-agnostic implementation work.

User direction recorded 2026-07-27:

> Inspect every page first. Record the problems and prepare one cleanup plan. Do not begin the cleanup until the user finishes reviewing the other pages and explicitly approves implementation.

This document is the durable record for the workflow review. On 2026-07-27 the user explicitly approved implementation of the consolidated cleanup, including user-controlled Gemini web research and bounded TTS voice controls. The implementation remains limited by `SCOPE.md` and the existing local architecture.

## Product Principle

The platform must be powerful without feeling complicated.

- A beginner should be guided through the entire process with clear defaults and plain language.
- An experienced user may reveal advanced controls and fine-tune the result.
- Advanced choices must not clutter the default workflow.
- Gemini should ask only for information that materially improves the requested result.
- The user must always know what is happening, what was saved, what happens next, and where finished work can be found.
- Do not hard-gate the number of clips or force one video type.
- Preserve the existing local analysis, validation, rendering, and approval backend.

## Agnostic Product Review

### Current assessment

The processing architecture is mostly industry-agnostic:

- It accepts a user-supplied video and project goal.
- Candidate selection is driven by source evidence and the saved request.
- Planning supports teaching, demonstration, proof, thought leadership, promotion, announcements, and engagement.
- Audience, industry, destinations, tone, key points, constraints, and call to action are project data rather than estate-sale code paths.

The current product surface is not fully agnostic:

- The upload prompt uses an estate-sale cataloging example.
- The creative-audience prompt uses estate-sale business owners as its example.
- Branding, page headings, buttons, drafts, downloads, and completion messages repeatedly say `social video`.
- The narration validator requires exactly four timed visual beats regardless of the video's scope.
- Guidance emphasizes short-form social platforms even when the destination is a website, training library, product demo, internal communication, education, sales enablement, event, support, or another format.

The estate-sale audience and workflow belong only to project `example-project-a`. They must not become defaults for a new project.

### Required agnostic behavior

- Start every project without an industry assumption.
- Let the user's goal, source, audience, destination, and constraints determine the workflow.
- Use neutral interface examples or context-aware examples derived from the current project.
- Describe outputs as `videos` or `drafts` unless the project specifically targets social media.
- Let Gemini determine what information is materially needed for the requested outcome.
- Use adaptable structures rather than one fixed beat count or duration.
- Keep advanced controls available but hidden by default.
- Save industry-specific research and recommendations only inside the current project.
- Never claim one universal formula or guaranteed performance.

## Current Flow Assessment

The backend stages are valuable, but the user-facing flow is not currently good enough.

Confirmed causes:

- Planning conversation and visible plan can disagree.
- The user must click one changing button three times to complete analysis and reach clip review.
- Processing language is vague and lacks a durable heartbeat.
- A single browser polling failure silently stops updates.
- Candidate review controls and navigation compete for attention.
- Shared direction, individual direction, saving, and draft creation are not clearly separated.
- The multi-draft queue exists only in browser memory.
- One clip failure can make the project look failed.
- Finished drafts and exports do not have one obvious project-level destination.
- Reopening work can return the user to an earlier form and invite duplicate creation.

Target simple flow:

1. Upload a source and state the desired outcome.
2. Use Gemini planning only as needed; show the live plan and allow uncertainty.
3. Click one `Analyze this video` action and see exact progress.
4. Review Gemini's source-grounded clip suggestions.
5. Set one shared direction, with optional hidden per-clip overrides.
6. Create the requested drafts with a durable queue and clear per-clip state.
7. Review every result in one place, approve, and export.

Each step should have one obvious primary action, a truthful saved state, and a clear next destination.

## Implementation Authorization

- Implement the cleanup in the recorded end-to-end order.
- Preserve the completed current render and do not restart while media work is active.
- Keep the existing validated Gemini, source-preservation, TTS synchronization, FFmpeg, human-review, and export boundaries.
- Add only the user-approved planning research, durable progress/queue state, simplified controls, results overview, safe provider diagnostics, and bounded built-in voice controls.
- Do not add a service, framework, database, external queue, publishing integration, or unbounded agent capability.

## Step 1 — Planning Page Findings

Page heading:

> Plan what this video should accomplish

### Confirmed problems

1. Gemini is told it is a general video strategist but is not clearly told what this application is.
2. Gemini is not told that the user has already uploaded a source video.
3. Gemini receives candidate counts but not the source filename, duration, audio state, or current processing stage.
4. Because that context is missing, Gemini asked whether the user already had footage.
5. The interview currently does not inspect the uploaded video. The actual video analysis happens later.
6. The natural conversation and the structured `Current plan` are separate records.
7. A conversation turn can succeed without updating the structured plan.
8. The saved plan remained incomplete after the user supplied useful information:
   - Audience remained blank after the user said `estate sale planners`.
   - Industry remained blank.
   - The instruction to remain faithful to the original video was present only in conversation.
9. Gemini said the brief was complete while the saved `ready` value remained false.
10. The `Current plan` card does not display every saved field. It omits industry, key points, constraints, and call to action.
11. `Continue whenever you are ready` incorrectly describes the user's readiness when the underlying value actually represents Gemini's structured-plan status.
12. The interface does not clearly distinguish user-supplied facts from Gemini recommendations.
13. An earlier failed turn left a duplicate user message in the saved conversation.
14. The interview did not have website research available and incorrectly had to tell the user that it could not inspect the supplied site.
15. The user cannot tell whether a planning response changed the plan used by downstream analysis.

### Step 1 button placement

The user directed that the blue analysis button belong inside the `Current plan` card, not beside the page heading.

The source markup and CSS were adjusted accordingly before the implementation hold. No backend behavior changed and the server was not restarted for that adjustment.

### Current hidden multi-click flow

The current blue button represents three different actions:

1. `Analyze with this plan`
   - Runs the local audio check and transcription.
2. `Find my best clips`
   - Requires another click.
   - Runs Gemini selection, boundary correction, and local preview generation.
3. `Continue to your videos`
   - Requires a third click.
   - Finally opens Step 2.

While processing, the page says only `Working on your video`. It does not identify the active stage. Completion does not automatically advance to Step 2.

### Required Step 1 correction

1. Give Gemini explicit platform and source context:
   - This is a local video-planning and clip-generation application.
   - A source video has already been uploaded and preserved locally.
   - The interview gathers direction for analyzing and editing that existing source.
   - Gemini must never ask whether footage exists.
   - Include safe source metadata and the current project stage.
2. Keep natural conversation separate from execution validation, but make the visible plan reliably reflect the saved conversation.
3. Show all meaningful plan fields and distinguish:
   - User facts
   - Gemini recommendations
   - Unresolved decisions
4. Replace ambiguous readiness language with truthful states:
   - `Building your plan`
   - `One useful question remains`
   - `Plan ready to analyze`
   - `Plan update failed — your conversation is still saved`
5. Do not hard-gate progress. If the user does not know, Gemini should recommend a sensible default.
6. Use one primary action: `Analyze this video`.
7. That one action should orchestrate the existing stages:
   - Check the source locally
   - Detect and transcribe speech when present
   - Ask Gemini to select source-grounded clips
   - Correct boundaries deterministically
   - Generate local previews
8. Show the actual active stage instead of generic working text.
9. When previews are ready, automatically open Step 2.
10. On failure, name the failed stage and retry only that stage.
11. On refresh or resume, reconstruct the correct state from the saved project.

## Google Search and Website Inspection

User requirement:

> Give the Gemini chat web search. It should be able to inspect a website.

Planned behavior:

- Enable Gemini's built-in `google_search` tool for planning research.
- Enable Gemini's `url_context` tool so it can inspect a public URL explicitly supplied by the user.
- Allow Gemini to decide when search materially improves the plan.
- Do not search merely because the tool is available.
- Show and save the public source links used by Gemini.
- State clearly when a URL could not be retrieved.
- Never treat remote search results as durable project memory; save the relevant findings and citations locally.
- Never expose the API key to the browser, project JSON, logs, or documentation.
- Do not give Gemini access to local commands, private network addresses, or arbitrary application control.

Official implementation references reviewed:

- <https://ai.google.dev/gemini-api/docs/google-search>
- <https://ai.google.dev/gemini-api/docs/url-context>

## Live Processing Observation

During this audit, project `example-project-a` had already completed:

- Intake
- Local transcription/speech assessment
- Gemini selection
- Boundary correction

It had three candidates and was actively rendering local previews. The page did not communicate which preview was complete, active, or waiting. This is evidence for the progress-display correction; it is not authorization to change rendering behavior.

## Job Synchronization and Heartbeat Review

### Confirmed current behavior

- The browser polls the project endpoint every two seconds only while the project status is `analyzing` or `rendering`.
- A single polling request failure is caught silently and permanently stops polling.
- During a long operation, project JSON is normally updated only at the beginning and at success or failure. There is no persisted operation heartbeat.
- The active state records only a broad stage and optional candidate. It has no operation ID, start time, heartbeat time, progress count, current milestone, or retry information.
- FFmpeg progress is not parsed or persisted, so the UI cannot distinguish an active encode from a stalled encode.
- The current multi-draft queue exists only in browser JavaScript memory. Refreshing, closing the page, or losing the browser connection loses the queue even if the current server-side draft continues.
- A server restart converts every saved `analyzing` or `rendering` project into a generic interrupted failure, without a durable operation record explaining exactly what completed.
- During the live Clip 1 retry, one status request temporarily failed while Uvicorn and FFmpeg remained active. This demonstrates that the current browser logic could silently lose contact with a healthy job.

### Required heartbeat correction

Keep the one-process/local-JSON architecture. Do not add Redis, Celery, WebSockets, a database, or another service.

1. Add one durable `active_operation` record to project JSON:
   - Stable operation ID
   - Operation type
   - Candidate ID when applicable
   - Exact milestone
   - Started time
   - Last heartbeat time
   - Completed and total work units when measurable
   - Safe provider/model status
   - Retryable failure category
2. Update that record at meaningful boundaries and at a bounded heartbeat interval during long local work.
3. Run FFmpeg with its machine-readable progress output and persist throttled progress updates rather than parsing human console text.
4. Keep project JSON as the only source of truth; the browser renders the newest state revision and ignores older responses.
5. Do not stop browser polling after one network failure:
   - Show `Connection interrupted — work continues locally`.
   - Retry with bounded backoff.
   - On reconnection, reload the saved operation.
6. Persist a user-started multi-clip queue locally. The browser may display and cancel future items, but it must not be the only owner of queue state.
7. On restart, inspect the durable operation and local artifacts, then mark only the interrupted operation retryable. Preserve every completed clip and completed stage.
8. Show plain-language progress such as:
   - `Planning Clip 1 with Gemini`
   - `Generating one narration track`
   - `Aligning narration to the screen recording`
   - `Rendering Clip 1 — 63%`
   - `Clip 1 complete — starting Clip 2`

### Audio/video synchronization correction

Job heartbeat and media synchronization must remain separate:

- Heartbeat answers whether the local job is alive and where it is.
- Word alignment answers whether narration, captions, and visuals match.

Preserve the current working beat-level media sync while reducing calls as documented under `Required narration call optimization`. Test the continuous-read alternative against the current result before adopting it. Do not use provider request activity as the job heartbeat and do not use browser polling as media synchronization.

## Step 2 — Candidate Review

Known issue recorded for later inspection:

- The placement and relationship of `Keep this clip`, `Skip this clip`, `Decide later`, playback, explanation, Previous/Next, and the final continue action are confusing.

Do not finalize a Step 2 redesign until the user inspects that page again.

## Creative Direction and Draft Pages

Known issues recorded for later inspection:

- Too many visible buttons and unclear primary actions.
- `Save direction` is confusing when reuse is not obvious.
- A user needs one shared direction for every kept clip, with an optional per-clip override.
- Draft creation and saving states appear inconsistent across clips.
- The interface does not make it obvious whether each clip needs a separate manual create action.
- Finished drafts are difficult to find.
- Re-entering a clip can return the user to `Direct your finished social video` and invite duplicate draft creation.
- The user can move in circles without a clear project-level completion view.
- The platform must clearly separate:
  - Shared project direction
  - Optional individual clip direction
  - Draft creation
  - Draft review
  - Approval
  - Full-resolution export
  - Location of completed videos

### Observed first-draft failure

For project `example-project-a`, all three selected source previews were created successfully. The first later creative-draft attempt failed during its Gemini-dependent planning/narration work because the provider reported a quota or rate-limit condition.

- The uploaded source was not damaged.
- The three selected clip previews remain available.
- Local frame extraction for `clip-01` completed.
- No creative narration draft or newly rendered result was created for `clip-01`.
- `clip-02` and `clip-03` had not begun creative draft creation.
- The application marked the whole editorial area `failed`, which made a single failed draft operation look like the video or project had failed.
- The saved error combines Gemini quota, billing, and rate-limit conditions into one message, so the interface cannot currently tell the user which provider limit was reached.
- The likely exhausted category was Gemini 3.1 Flash TTS. The reported usage was already `8 / 10` RPM and `93 / 100` RPD. One creative draft is not one TTS request: current validation requires exactly four narration beats, local code requests speech separately for each beat, and it may request a second read when pacing is outside tolerance. One plan attempt can therefore require as many as eight TTS requests. Because a failed pacing gate may trigger two complete plan corrections and repeat synthesis, the current theoretical draft maximum is twenty-four TTS requests.
- Follow-up correction: the displayed table was labeled as peak usage over the previous 28 days, not confirmed live usage for the failed request. The user also reported that today's Gemini usage was not yet visible. The TTS category is the closest displayed constraint, but the repository does not retain enough safe provider detail to prove whether the failure was TTS RPM, TTS RPD, a spend limit, delayed reporting, a different Google project, or a false-positive classification.
- Key verification result: the Gemini key loaded by the running server exactly matched the project-local `.env`, but it did not match the key/project the user was viewing in Google AI Studio. The application was therefore using a different Gemini key and Google project from the dashboard being inspected. This explains why the application's calls were absent from that dashboard and makes an exhausted limit on the older `.env` key/project plausible.

Required cleanup behavior:

- Name the exact failed operation and clip: for example, `Clip 1 draft planning failed`.
- Keep source-analysis and preview success visibly separate from draft-generation failure.
- Show other clips as `Not started`, not failed.
- Provide one retry action for the failed clip and one resume action for the remaining queue.
- Never imply the source video, selected previews, or completed work was lost.
- Preserve the provider's safe limit category when available so the user can distinguish a temporary rate limit from exhausted daily quota or billing configuration.
- Persist a safe provider diagnostic containing the operation, model, HTTP status, provider reason, quota metric/category, and retry-after value when supplied. Never persist the API key, request payload, private prompt, or provider thought trace.
- Show the model and operation that failed in the UI instead of converting every error containing `429`, `quota`, or `rate limit` into the same assertion.
- Estimate and disclose the number of TTS calls before starting a multi-clip queue; do not begin a batch that cannot fit within a known remaining limit.
- Reduce avoidable TTS calls while preserving natural timing, and stop before exceeding a provider limit rather than failing midway through an unexplained “video” operation.

### Required narration call optimization

User validation: the current narration synchronization works. Treat it as the quality baseline. The problem is the number of Gemini calls used to achieve that synchronization.

Make the lowest-risk correction first:

1. Keep the current four source-aligned narration beats.
2. Strengthen local word and duration validation before any TTS call.
3. Make at most one initial TTS request per beat.
4. Use local silence padding and tightly bounded pitch-preserving tempo correction instead of automatically requesting a second read.
5. Cache each accepted beat by its exact text, voice, and delivery direction. If Gemini revises only one beat, reuse the other accepted audio instead of regenerating all four.
6. Apply a hard, visible request budget per video. A correction that would exceed it stops before making another provider call.

This preserves the working beat-level sync while reducing the normal draft from as many as eight TTS calls to four and prevents the hidden twenty-four-call worst case.

Then test a lower-call continuous-read pipeline against that baseline:

1. Gemini's text/director pass maps each visual section to a short narration sentence and target time window.
2. Local validation checks the complete script and each sentence against conservative word budgets before any TTS request is made.
3. Send the complete approved script to Gemini TTS as one natural continuous read.
4. Run the returned audio through the existing local transcription capability to obtain actual word timestamps.
5. Deterministically match those words back to the planned sentences and visual sections.
6. Split only at detected sentence/silence boundaries, place the aligned narration on the visual timeline, and derive captions from the actual audio timestamps.
7. Correct small timing differences locally with silence placement and a tightly bounded pitch-preserving tempo adjustment.
8. If the complete read cannot fit, allow at most one text-plan correction and one additional complete TTS read. Stop after that with a specific explanation.

Adopt the continuous-read path only if automated timing checks and human review prove that it preserves or improves the currently working synchronization.

Long-term target behavior:

- Normally one TTS request per video; hard maximum two.
- No separate TTS request for every beat.
- No repeated TTS loop hidden inside self-correction.
- One continuous voice performance without losing the current visual alignment.
- Captions and visual changes follow measured speech timing.
- Existing local source preservation, validation, FFmpeg composition, and human approval remain unchanged.

The four-call synchronization-preserving optimization is approved for implementation. The continuous-read alternative remains a later benchmark only and must not replace the working path without automated and human quality evidence.

## End-to-End Cleanup Order

After explicit user approval:

1. Consolidate all page findings into one end-to-end page and button map.
2. Correct Step 1 and verify it with the user.
3. Correct Step 2 and verify it with the user.
4. Correct creative direction, draft creation, results, approval, and export.
5. Test new, incomplete, failed, resumed, and already-analyzed projects.
6. Update the main README with the final verified workflow.
7. Perform the GitHub-readiness audit:
   - Secrets and API keys
   - Ignored runtime files and generated media
   - Local paths and personal data
   - Documentation accuracy
   - Repository initialization and clean upload contents

## Acceptance Checks for the Final Cleanup

- The user always knows the current stage.
- Every visible button has one stable purpose.
- One click begins the complete source-analysis chain.
- The planning page advances to Step 2 when previews are ready.
- Gemini knows the platform and knows a source has already been uploaded.
- A supplied public website can be inspected with visible citations.
- The visible plan matches the saved conversation.
- Beginners can proceed with recommendations and no hard gate.
- Advanced controls remain hidden until explicitly enabled.
- Shared direction applies to all clips unless the user chooses an individual override.
- Every draft and final video has one obvious project-level location.
- Refreshing or resuming never sends the user in circles.
- Completed work is never silently repeated or overwritten.
- Existing backend validation, source preservation, and human approval remain intact.
