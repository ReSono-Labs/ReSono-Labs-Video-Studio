# Progress

## 2026-07-28 — Compact project rename/delete correction

Status: Implemented, deterministically validated, rebuilt, and running locally.

User approval: add project rename and confirmed deletion of a project and all of its local files from the project screen, while keeping edit/delete controls small and avoiding button clutter.

Exact subtask: add one compact project-row overflow menu on the existing local project home. Rename stores a separate display name without changing source metadata. Confirmed deletion removes only the validated project's work/output directories and is refused while local work is active.

Invariants: one process/page, local JSON, no caller path, no bulk actions, no dashboard/search/filtering, no source mutation during rename, no deletion during active work, no dependency/service/database/queue/provider/render/publishing change.

Entry context recheck:

- [x] Read the required governing documents completely in the mandated order.
- [x] Reread `GROUNDING-BASELINE.md`, `SCOPE.md`, and Phases 0–5 before entering this Phase 5 project-home correction.
- [x] Identified the exact unchecked correction in `BUILD_PLAN.md` and confirmed the user's explicit scope approval.
- [x] Confirmed a separate optional display-name field is required because the current UI name is the preserved source filename.
- [x] Confirmed deletion must resolve only generated project IDs below the configured work/output roots and must coordinate with the existing one-operation lock.

Implemented:

- [x] Added optional `ProjectState.display_name`; legacy project JSON loads with `null` and every project summary falls back to the preserved source filename.
- [x] Added one compact three-dot menu per saved-project row. `Rename` and `Delete project` appear only inside that menu and do not appear throughout the focused work views.
- [x] Rename normalizes a nonblank name of at most 100 characters and atomically saves only the display label. The original source filename, working path, hash, and bytes remain unchanged.
- [x] Delete requires browser confirmation and a strict server body containing only `confirmed: true`; caller paths and extra fields are rejected.
- [x] Both operations coordinate with the existing one-operation lock and independently reject a project whose durable operation is still active.
- [x] Delete derives only the validated generated project ID beneath the configured work/output roots, removes those two directories, and leaves every other project untouched.
- [x] Updated the scope, build, technical, acceptance, README, and changelog contracts without adding a project dashboard or bulk-management surface.

Evidence:

- Focused project-store/API suite: 23 passed.
- Complete deterministic suite: 162 passed in 6.58 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Python compilation, JavaScript syntax, and `git diff --check` passed.
- Regression coverage proves legacy display fallback, rename persistence, source-byte preservation, confirmation refusal, active-operation refusal, caller-path rejection, target work/output deletion, and non-target preservation.
- The retained real project `68d843433079` was checked before restart and remains `complete` with no active operation; no project-management action was invoked against it.
- Rebuilt through `./run.sh` and restarted the idle server at `127.0.0.1:8765` as PID `512999`.
- Live HTTP/UI verification returned 200, exposed legacy source-name fallback in every saved-project summary, served the new rename/delete JavaScript, and showed one small three-dot action per project row in a 1440×900 headless browser capture.
- No live rename or deletion was invoked; all real local project directories and outputs remain untouched.

### Compact Project Rename/Delete Context Recheck

- [x] Reread `GROUNDING-BASELINE.md`, `SCOPE.md`, Phases 0–5 and the new correction in `BUILD_PLAN.md`, and the prior phase completion/context evidence.
- [x] Compared the implementation with the approved project-home goal, explicit non-goals, local privacy boundary, source-preservation rule, and one-operation constraint.
- [x] Confirmed rename changes no source metadata or media, and deletion is the user's explicit destructive action with both browser and server confirmation.
- [x] Confirmed no arbitrary path, bulk action, search/filter, dashboard, second page/process, dependency, database, queue, provider action, renderer behavior, publishing path, or unrelated feature was added.

Result: saved projects now have compact, local lifecycle controls without turning the project picker or focused workflow into a management dashboard.

## 2026-07-28 — Local finished-output folder action

Status: Implemented and deterministically validated.

User approval: replace the small final-video download link with a much larger action, then corrected the action to `Open finished video folder` because the export is already local; update the changelog and GitHub.

Exact subtask: replace both completed visual and narrated output links with one prominent button that opens only the current project's configured output directory through a narrow user-triggered local endpoint.

Invariants: no caller-supplied path, no source/output mutation, no render, download copy, upload, publishing, new page, dependency, database, queue, or general file browser.

Implemented:

- [x] Replaced both completed visual-revision and narrated-export text links with one shared large, primary, full-width `Open finished video folder` button.
- [x] Added one narrow project API action that loads the project and derives only `Settings.output_dir / project_id`; the browser supplies no path.
- [x] Requires the resolved directory to remain directly beneath the configured output root and contain a non-temporary finished MP4 before invoking the opener.
- [x] Uses `xdg-open` through an argument array with no shell. The action does not render, alter, copy, upload, or publish media.
- [x] Added an application-factory test seam for the desktop opener without adding a dependency.
- [x] Updated `CHANGELOG.md`, public workflow documentation, scope, technical contract, build plan, and acceptance criteria.

Evidence:

- Python compilation, JavaScript syntax, and `git diff --check` passed.
- Focused API/UI suite: 12 passed.
- Complete deterministic suite: 156 passed in 11.24 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Tests prove the UI contains `Open finished video folder` and no `Download finished video`, the endpoint passes only the exact resolved project output directory to the opener, and no opener runs without a finished MP4.
- Project `68d843433079` was idle and complete before implementation; its finished export and source were not changed.

### Local Finished-Output Folder Context Recheck

- [x] Confirmed this is the user-approved final-output presentation correction and not a file-management feature.
- [x] Confirmed the server accepts no path, filename, command, or shell input and can open only the fixed configured project output directory.
- [x] Confirmed approval, export validation, source preservation, output persistence, and all AI/render behavior remain unchanged.
- [x] Confirmed no dependency, process, page, database, queue, provider action, publishing path, automatic launch, or unrelated feature was added.

Result: approved local exports now expose the appropriate prominent local action—open their containing folder—rather than presenting an understated browser download link.

## 2026-07-28 — Failed-draft resolution progress tracking

Status: Implemented and deterministically validated; server restart intentionally deferred while the owner's final export is running.

User approval: add progress tracking after the first review-screen resolution run, and correct the misleading top-level `Rendering locally` label.

Exact subtask: use the existing local `active_operation` record and polling UI to report truthful resolution milestones for Gemini work, validation, narration generation, and local rendering. Preserve the completed recovered draft and all existing workflow behavior.

The first live recovery completed before implementation: project `68d843433079` returned to `review`, its queue item became `draft_ready`, `clip-01-v1-narration-1.wav` was created, and the review MP4 completed at 2026-07-29T00:39:54Z with no error.

Invariants: one process/page/operation, local JSON authority, no inferred percentage, no provider or render restart, no media mutation, no new dependency/service/queue, and no change to the validated resolution gates.

Implemented:

- [x] Failed-draft resolution now creates an existing-type durable `active_operation` record before its background thread starts and maintains its heartbeat.
- [x] The narration service reports truthful saved milestones: checking the saved plan against bounded video, resolving the exact failure with Gemini, validating Gemini's replacement, generating narration audio, and rendering the review video locally.
- [x] Existing browser polling already displays `active_operation.milestone`, so refresh resumes the exact saved label instead of falling through to generic `Rendering locally`.
- [x] Terminal resolution updates the clip queue item and clears the active operation.
- [x] `Resolve with Gemini` is now a primary, large, full-card-width action; its request behavior is unchanged.

Evidence:

- Python compilation, JavaScript syntax, and `git diff --check` passed.
- Focused queue/narration/API suite: 41 passed.
- Complete deterministic suite: 154 passed in 10.26 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- The queue regression holds a fake resolution open, confirms the live durable milestone and candidate identity through the API, then confirms success clears the active operation.
- The first combined validation invocation reproduced the repository's known no-output pytest stall and was interrupted; independent focused and complete invocations passed.
- The server was not restarted, per the owner's explicit instruction. At the final check, project `68d843433079` remained in `rendering`/`export` with no error and a growing temporary final MP4; no server or media operation was interrupted.

### Failed-Draft Resolution Progress Context Recheck

- [x] Confirmed the change uses the existing `ActiveOperation`, heartbeat, polling, and project header rather than adding a progress service, inferred timer, page, or queue.
- [x] Confirmed milestone writes do not alter Gemini prompts, correction limits, TTS behavior, render commands, source media, recovered review draft, or export approval.
- [x] Confirmed the larger action changes only presentation; the candidate-specific explicit resolution route and one-operation lock remain unchanged.
- [x] Confirmed no dependency, process, database, framework, provider action, general editor control, or publishing behavior was added.

Result: the next failed-draft resolution will expose truthful refresh-safe stages and a prominent recovery action after the owner permits an idle server restart.

## 2026-07-28 — Failed-draft review resolution correction

Status: Implemented, deterministically validated, and running on the idle local server.

User approval: make a failed draft resolvable from `Review & export` with the same logic and flow as the post-draft `Make edits` action. Send Gemini the issue and all saved context; do not require returning to draft setup.

Exact subtask:

- Preserve the failed narration attempt and correction record.
- Reconstruct the saved brief, creative direction, rejected complete plan, exact local gate failure/measurements, and bounded source-video windows.
- Add one clip-specific resolution action to the existing results card.
- Require the replacement to pass the existing deterministic and direct-video gates before saving a new review draft.
- Keep provider interruption retryable under the existing one-operation lock.

Invariants: one process, one page, local JSON, bounded uploads and deletion, strict schemas, source/prior-artifact preservation, Gemini-only synthetic voice, local-only execution, approval-only export, and no new dependency, queue service, editor timeline, or publishing path.

Implemented:

- [x] Replaced the failed result card's `Return to draft setup` action with `Resolve with Gemini`; `Not created` alone still returns to setup.
- [x] Added one candidate-specific action inside the existing narration route family and one-operation lock. It reconstructs the saved voice, delivery, brief, shared/per-clip direction, and current bounded context without adding a queue service or page.
- [x] Restores the latest complete revised/rejected plan from the durable correction record instead of asking Gemini to start a new plan.
- [x] Sends the regenerated current task context and the original failed-attempt prompt, exact local gate failure, sanitized timing measurements when present, complete rejected plan, and actual bounded video windows in the correction request.
- [x] Re-runs direct-video claim verification, deterministic plan validation, measured TTS scheduling, caption validation, and local rendering before adding a narration draft.
- [x] Preserves earlier correction attempts across resolution runs. A provider interruption leaves the last rejected plan and issue in `awaiting_gemini_self_correction` state for another explicit click.
- [x] Fixed terminal failure persistence: when two automatic corrections are exhausted, the final newly observed gate failure and rejected plan are appended before `correction_limit_reached` is saved.
- [x] Keeps temporary Gemini video deletion in the correction success/failure `finally` path and preserves source/prior artifacts.

Evidence:

- Python compilation passed: `./.venv/bin/python -m compileall -q src tests`.
- JavaScript syntax passed: `node --check src/resono_clipper/static/app.js`.
- Patch validation passed: `git diff --check`.
- Focused narration/queue/API suite: 41 passed.
- Complete deterministic suite: 154 passed in 6.16 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Regression coverage proves the review endpoint uses saved direction and changes a failed queue item only after success; correction includes bounded video and deletes it; the latest durable plan/context/audit restore; and the result UI exposes the new action.
- Two combined shell invocations stalled without test output after collection and were interrupted; the identical focused and complete pytest invocations run independently completed with no repeatable test failure.
- Restarted the idle server on the validated build. Live `/assets/app.js` contains the candidate-specific resolution route and `Resolve with Gemini`; project `68d843433079` remains `review` with no active operation, its queue item remains `failed`, and its source hash remains `3fec106bd3ee876bbe776160ae8620d421ec22f076368d6af888a28d6218be17`. No provider call was triggered.

Decisions:

- Treat a failed plan as a revision input, not a missing draft setup input.
- Revalidate the saved latest plan first. This recovers a valid correction returned just before a provider interruption without needless replanning; any actual remaining failure is derived locally and sent with the complete context.
- Give each explicit resolution run the same bounded two-correction allowance while retaining all prior attempts in one learning record.
- Do not automatically trigger resolution. The provider call remains an explicit cost-bearing user action on the failed result.

### Failed-Draft Review Resolution Context Recheck

- [x] Reread `GROUNDING-BASELINE.md`, `SCOPE.md`, the active correction and prior phases in `BUILD_PLAN.md`, `EDITORIAL_PHASE_TWO.md`, and earlier completion/context evidence.
- [x] Confirmed the correction implements the approved review/revision workflow and keeps human initiation, strict schemas, direct-video evidence, deterministic gates, local rendering, and approval-only export.
- [x] Confirmed the failed source, candidate, rejected plans, learning record, voice/direction, and prior artifacts are preserved; a replacement is appended only after validation.
- [x] Confirmed the one-operation lock, local JSON authority, bounded source windows, remote cleanup, Gemini-only voice, and provider retry behavior remain intact.
- [x] Confirmed no dependency, process, page, database, external queue, framework, general agent tool, arbitrary editor, publishing action, or unrelated feature was added.

Result: failed narration is now a first-class review-state revision path matching the existing `Make edits` interaction pattern, rather than a circular return to draft setup.

## 2026-07-28 — Planning readiness and zero-result recovery correction

Status: Implemented and deterministically validated; live server restart and browser rerun remain.

User approval: disable analysis until the user has gone through the saved planning chat, fix the blank zero-candidate Step 2, and reset project `68d843433079` so its completed plan can guide a new analysis.

Exact subtask:

- Gate the first analysis on `InterviewDocument.ready` in both the browser and server.
- Preserve adaptive one-question planning, uncertainty input, and no fixed turn count.
- Render the already-saved insufficient-material explanation when Gemini validly returns zero candidates.
- Back up and reset only the affected project's selection/boundary/framing/preview completion. Preserve its source, transcript, request, and ready interview.

Build contract:

- Success: a premature analysis request starts no operation; a ready interview permits the existing analysis chain; zero candidates produce a visible explanation; the reset project remains post-transcription and ready to analyze again.
- Permitted files: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, `README.md`, `PROGRESS.md`, the existing FastAPI analysis route, existing vanilla Step 1/2 renderer, and focused tests.
- Invariants: one process/operation, local JSON, source preservation, strict Gemini selection, visual-only behavior, remote cleanup, candidate validation, and all later review/render/approval behavior remain unchanged.
- Rollback: tracked changes are reviewable through Git; ignored project JSON and `analysis.json` are copied to a dated local backup before reset.
- No new dependency, route family, page, service, provider, prompt authority, renderer treatment, database, queue, or publishing path.

Implemented:

- [x] `Analyze source video` stays disabled until the loaded local interview has `ready: true`; its label and explanation state why.
- [x] `POST /api/projects/{id}/analyze` independently returns HTTP 409 before acquiring the operation lock when planning is not ready.
- [x] A valid zero-candidate project renders `No moments found`, the saved project warnings/insufficient explanation, and a return-to-plan action instead of an empty Step 2.
- [x] Switching projects clears any previously loaded interview before calculating readiness, so one project's ready state cannot enable another project.
- [x] Existing ready-interview analysis tests retain the unchanged transcription→selection→preview chain.
- [x] Project `68d843433079` was backed up under ignored local `recovery/pre-reset-20260728-planning-gate/` and reset to `ready` with completed stages `intake` and `transcription` only. Its candidate list remains empty, its interview remains ready, and only the obsolete insufficient-result warning was removed from active state.

Evidence:

- Focused API/interview/transcription/preview suite: 48 passed.
- Complete verbose deterministic suite: 151 passed in 7.13 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Python compilation, JavaScript syntax, and `git diff --check` passed.
- The first quiet full-suite invocation reproduced the repository's previously recorded no-output stall and was interrupted; the identical verbose suite completed with no repeatable failure.
- Reset validation: `ready ['intake', 'transcription'] 0 True`, proving project status, completed stages, candidate count, and interview readiness.
- Source SHA-256 before and after reset: `3fec106bd3ee876bbe776160ae8620d421ec22f076368d6af888a28d6218be17`.
- Restarted the idle localhost server onto the validated build. `GET /` returns 200; the live project API reports `ready`, `['intake', 'transcription']`, zero candidates, and no active operation; the live interview API reports `ready: true`.

Decisions:

- Gate on the persisted `ready` field rather than turn count, brief-field count, or browser memory.
- Keep a zero-candidate Gemini response valid; the correction is truthful presentation, not a forced candidate or fixed local fallback.
- Preserve the completed visual-only transcription so the rerun starts at Gemini selection and does not repeat local speech processing.

### Planning Readiness and Zero-Result Recovery Context Recheck

- [x] Reread `GROUNDING-BASELINE.md`, `SCOPE.md`, the active correction and every earlier phase in `BUILD_PLAN.md`, `EDITORIAL_PHASE_TWO.md`, and prior completion/context evidence in this file.
- [x] Confirmed the user's explicit scope change replaces only the prior advisory planning gate; adaptive questions, uncertainty handling, local durable context, Gemini selection, and later creative direction remain intact.
- [x] Confirmed the zero-result UI reports Gemini's saved decision and does not invent a candidate, fixed timestamp, transcript, caption, or local selection fallback.
- [x] Confirmed the reset preserved the source hash, completed local transcription, request, ready interview, and recovery copies while removing only stale downstream completion.
- [x] Confirmed no dependency, provider, process, page, route family, database, queue, framework, renderer behavior, publishing path, or unrelated feature was added.
- [x] Re-ran the contradiction scan: active governing/runtime language consistently requires persisted readiness, while fixed turn counts and forced candidates remain prohibited.

Result: the correction is limited to a ready-plan analysis gate, truthful empty-result presentation, and recoverable reset of the affected ignored local project.

## 2026-07-28 — Duration-agnostic Gemini correction planning candidate

Status: DA-A through DA-G pass deterministic gates. The refreshed owner-authorized DA-H run produced a reviewable 65.28-second voice/text preview with complete measured speech/explicit-silence coverage. Internal acceptance passes; owner visual/audio review and explicit approval remain pending. The feature candidate is not merged.

### DA-H Refreshed Live Acceptance — 2026-07-28

Owner authority: diagnose and correct the system defects, perform live Gemini tests, preserve rollback, and keep behavior dependent on each user's saved direction rather than this acceptance video's content or duration.

Corrections completed:

- Replaced narration planning from image-window summaries/text-only aggregation with direct bounded video evidence. A candidate no longer than one provider window is planned directly from that video; longer candidates use complete ordered video windows and direct claim verification against the relevant video windows.
- Added strict source hash, version, window, range, section, and beat identities to every direct-video response and verifier response. Local validation remains independent.
- Stopped treating Gemini-authored visible-action summaries as proof. Every speech claim must pass a second direct-video verdict with a timed visible-evidence description; broad, inferred, unsupported, or mistimed claims fail before TTS.
- Made self-correction independent of provider chat memory or temporary remote files. A correction receives the complete rejected structured plan and exact local failure from durable local state, then the corrected plan is reverified against freshly uploaded bounded video.
- Corrected measured post-speech tails deterministically. Exact PCM duration ends the speech/caption interval; the remainder of that already verified visible interval becomes an explicit caption-free silence record. Adjacent planned silence is expanded when present. A second full validation proves the final timeline remains ordered, contiguous, source-contained, and completely mapped to visual sections.
- Added an artifact-aware `Create revised narrated draft` action. Narration/text feedback can now create a new narration draft through the existing bounded narration path while preserving the older draft; the existing generic visual-revision path remains separate.
- Replaced active estate-specific example placeholders and active AI `short-video` role labels with content-neutral video-production language. `ReSono Labs Video Studio` remains the approved company/product brand. No estate, inventory, accepting-video duration, output count, or acceptance-run timestamp is hard-coded into the workflow.

Refreshed live evidence:

- Project/candidate/version: `ce29f1808c94` / `clip-01` / immutable `clip-01-v2`.
- Preserved source range and hash: `0.000–65.278345` seconds; SHA-256 `e9acbfb6d89a808ea7a49002f8ff0e9619e5fe79afa0301c0ee8ba9ce14d8685` before and after.
- User direction: full continuous source, `Kore`, clear/confident, no research, visible contemporaneous actions only, no part/episode label, no unsupported product/financial/outcome claims, and short exact captions only while audible.
- The first refreshed attempt passed direct-video factual verification but failed the exact-caption gate. The historical continuation path then failed because its temporary Gemini file had already been deleted. Stateless correction fixed that defect.
- The next attempt passed direct-video planning and verification but exposed the local implicit-tail rejection after TTS. No preview was published. Deterministic explicit-tail reconciliation fixed that system defect.
- The final live run used one bounded `0.000–65.278345` video request because this candidate fits inside the retained 120-second per-request window. Gemini returned six variable speech intervals. The second direct-video review accepted all six with exact visible evidence spanning opening research/navigation, report layout/options, field toggles, item preview, document pages, and the closing report summary.
- Six exact measured PCM intervals became six speech intervals plus six explicit measured quiet tails. Their ordered union covers `0.000–65.278` with no overlap or uncovered interval. Captions end inside the measured speech intervals and do not persist through the quiet tails.
- Accepted review artifact: `work/ce29f1808c94/editorial/narration/clip-01-v2-narration-2.mp4`.
- Media validation: 65.284 seconds; 540×960 H.264 video; 65.279-second AAC audio; byte-range GET returns `206 Partial Content` and `video/mp4`.
- Saved audit: `work/ce29f1808c94/editorial/narration-corrections/clip-01-v2-narration-2.json`, outcome `accepted_for_render`, with six supported direct-video verdicts and no correction attempt in the accepted run.
- Independent frame inspection confirmed the opening pricing-research screen, reports/export navigation, report options and toggles, item preview, ordered document-preview pages, and closing summary. The prior unsupported “financial summaries” narration is absent.
- Generated-word alignment was unavailable. The accepted artifact truthfully uses six phrase captions timed inside measured audio rather than invented word timestamps.
- The previous narration draft and failed-run records remain preserved. No full-resolution export was created.

Verification:

- `./.venv/bin/pytest tests/test_narration.py -q` — 27 passed after explicit-tail and stateless-correction coverage.
- `./.venv/bin/pytest -q` — 150 passed; one existing FastAPI/Starlette test-client deprecation warning.
- `node --check src/resono_clipper/static/app.js` — passed.
- `git diff --check` — passed.
- Active runtime scan found no universal 20–60, approximately 40-second, fixed-beat, estate, or inventory behavior in selection/revision/narration/UI paths. The approved 1,800-second source-input maximum and bounded provider/work-unit safety controls remain.

Current limitations:

- Source intake remains deliberately limited to positive-duration videos no longer than 30 minutes under the approved product scope. Output selection has no universal duration target inside that source.
- Provider requests remain bounded per work unit: 120-second overlapping video-context windows, bounded image windows, speech units no longer than 30 seconds, and finite correction/retry limits. Longer outputs scale by adding ordered validated work units.
- Exact generated-word timing is not guaranteed by Gemini TTS. When local generated-speech alignment cannot be validated, captions are phrase-timed from measured audio.
- Gemini availability, quota, latency, visual-reading errors, and long-form voice-quality drift remain external risks. Direct-video verification reduces unsupported/mistimed claims but cannot mathematically guarantee human editorial quality.
- The application processes one job at a time. Full-resolution export remains a separate owner approval.

Context recheck:

- [x] Rechecked `GROUNDING-BASELINE.md`, `SCOPE.md`, the active duration-agnostic phases and all earlier phase records, `EDITORIAL_PHASE_TWO.md`, and the acceptance contract.
- [x] Confirmed this correction changes only already-required grounding, correction, measured scheduling, narration-revision routing, and agnostic active wording.
- [x] Confirmed no dependency, provider, model, process, page, database, queue, publishing path, arbitrary editor timeline, or source mutation was added.
- [x] Confirmed local/remote `main` rollback remains `b627770`; the working branch remains `duration-agnostic-gemini-plan`.

Result: internal DA-H acceptance passes. The review preview is ready for owner inspection. Merge and full-resolution export remain unperformed pending owner direction.

### DA-H Revised-Draft Routing and Contract Evidence — 2026-07-28

Owner action: after saving two revision notes, the owner explicitly authorized diagnosing the failed request, correcting the system defect, and triggering the revision.

System defects and corrections:

- `DA-H-RG-F02` — **High, corrected and regression-tested.** The editorial provider schema accepted any syntactically valid source hash, candidate ID, version ID, and context range, while local validation later rejected mismatches under one vague “different local clip” message. The provider schema is now bound to the exact local identities and context, with the independent local validator retained.
- `DA-H-RG-F03` — **High, workflow defect, still open.** The generic `Resolve issues` route is intentionally limited to boundaries, one overlay, captions from source speech, and source-audio policy. It cannot revise an already generated Gemini narration. The owner’s narration/text-sync notes were nevertheless submitted through that route; it produced a truthful `needs_user_clarification` version rather than a revised video. The live recovery used the existing narration route and passed the owner’s instructions explicitly. A future UI/routing correction must prevent narration-draft feedback from appearing to be actionable through the incompatible generic route.
- The first failed browser request made no provider call because the server had been started without loading `GEMINI_API_KEY`. The notes remained saved. The server was restarted with the existing local environment file parsed without logging or persisting the secret.

Live revised-draft evidence:

- The generic retry created immutable `clip-01-v2` with `needs_user_clarification`; it did not alter the source or create a video and is preserved as workflow evidence.
- The owner-authorized narration revision then ran against the unchanged full `0.000–65.278345` second `clip-01-v2` range with the `Kore` voice, no research, no music, and explicit direction to omit every part number, summarize the complete workflow in the opening sentence, narrate only contemporaneous visible actions, and use short synchronized spoken phrases.
- The initial narration plan failed the local measured-PCM gate because an 8.2-second generated segment exceeded its 6.0-second visual interval. The bounded correction loop returned a shorter complete replacement plan; the local renderer then completed.
- The review artifact is `work/ce29f1808c94/editorial/narration/clip-01-v2-narration-1.mp4`: 65.284 seconds, 540×960 H.264 plus AAC audio. Its script and seven new caption events contain no `Part 1`/`Part one`.
- Generated-word alignment was unavailable. The system truthfully rendered seven measured phrase captions rather than fabricated word-by-word timing.
- The final semantic plan contains seven speech intervals and seven explicit intentional-silence intervals. However, measured audio ends before several declared speech-interval ends; the persisted schedule still contains uncovered tails before the explicit silence begins. Therefore `DA-H-RG-F01` remains open even though this artifact is available for owner review.
- `tests/test_revise.py` — **13 passed** after the exact-identity schema correction.
- Full suite — **147 passed**, with one existing Starlette test-client deprecation warning.

Acceptance result: the revised review video exists and may be inspected, but DA-H remains `BLOCKED/REOPEN`. Phrase timing is truthful but not word-exact, generic note routing remains misleading for narration feedback, and measured schedule reconciliation still requires a deterministic correction and a refreshed acceptance gate before merge.

### Phase DA-H Real Acceptance and Review-Gate Record — 2026-07-28

Review identity: `DA-H-RG-001`

Review perspective: internal self-review, separate from owner acceptance.

Frozen review contract:

- Original owner request: remove universal output timeframes, retain Gemini voice quality, keep this saved approximately 65-second project as one continuous output, preserve rollback, and do not force the same output count or boundaries on other projects.
- Grounding and build authority: `GB-DA-001-v0.2`, `DAIP-001-v0.2`, `DABC-001-v0.2`, the saved one-continuous-output request, and the owner’s explicit authorization for one live run.
- Candidate identity: commit `3264e350986880caa778709e8d7fc59b553a4538` on `duration-agnostic-gemini-plan`; rollback commit `b627770bdc79a62f73c2884be4cbacae7b122db4` remains on local and remote `main`.
- Required outcome: one source-contained continuous candidate around 65 seconds, complete bounded visual evidence, candidate-relative semantic narration, measured Gemini PCM, honest captions, one complete preview, no source/prior-artifact mutation, and no full-resolution export before owner review.
- Failure criteria: rejection or truncation at 60 seconds, forced four-beat narration, lost later visual evidence, fabricated word timing, any scheduled interval without audible narration or explicit justified silence, source/prior-artifact mutation, alternate voice provider, or an unreviewed full-resolution export.

Live execution evidence:

- [x] The live Gemini selection returned exactly one candidate covering `0.000–65.278345` seconds. These endpoints were returned by Gemini and source-contained validation; local code did not force them.
- [x] The persisted frame manifest contains ten ordered sections from opening through closing. The director handled them as two bounded visual windows plus one text-only aggregation rather than truncating the later source.
- [x] Gemini returned five variable semantic speech intervals, not four fixed beats. Five Gemini TTS requests produced five measured PCM segments using the allow-listed `Kore` voice. No alternate provider, music, voice clone, research call, or generated visual was used.
- [x] The exact candidate-length WAV is 65.278375 seconds. The rendered review preview is 65.284 seconds, 540×960 H.264 with AAC audio, and contains five burned-in phrase captions.
- [x] The source has an audio stream but no usable source speech. Generated-word alignment was therefore unavailable; the renderer truthfully used measured phrase intervals instead of fabricated word timestamps.
- [x] Gemini/provider token usage was not returned by this API response, so `script_usage`, `tts_usage`, and `tts_usages` remain null/empty rather than estimated.
- [x] The acceptance source hash equals the preserved failed-run source hash. The failed project’s source, earlier preview, project state, interview, correction record, and revision ledger remain present and unchanged. No full-resolution output was created.
- [x] The run remained healthy for approximately six minutes and completed; neither a 40-second product rule nor the former fixed whole-job deadline stopped it.

Blocking finding:

- `DA-H-RG-F01` — **High, implementation defect, `BLOCKED/REOPEN`.** The semantic intervals cover the candidate on paper, but the measured scheduled narration ends before the next speech interval begins. The saved schedule contains uncovered narration gaps at `9.120–12.000` (2.880s), `19.600–25.000` (5.400s), `40.000–42.000` (2.000s), `50.320–54.000` (3.680s), and `61.800–65.278` (3.478s). None is stored as an `intentional_silence` interval with a visible reason. This violates `GB-DA-001-v0.2` observable success item 7, `DABC-001-v0.2` Sections 4.6 and 5, and the Phase DA-E/DA-H no-uncovered-gap acceptance rule. The preserved source bed means the mixed preview is not necessarily acoustically silent, but that does not make the synthetic narration schedule truthful.

Material Decision Gate trace:

- Meaning: the baseline independently defines an unplanned gap as an uncovered interval caused by scheduling and requires intentional silence to be explicit and visually justified.
- Authority: owner-approved `OC-03`, `GB-DA-001-v0.2`, and `DABC-001-v0.2`; the rendered artifact and persisted measurements are verification evidence, not the source of the rule.
- Function: prevent the old arbitrary 1.25-second gate from being replaced by hidden, unlabeled narration holes.
- Alternative rejected: treating every speech slot’s unused tail as implicitly acceptable would make test/plan coverage authorize its own premise and would contradict the explicit-silence contract.
- Classification: correcting scheduled-coverage validation is already-required behavior, not new design. Any policy that silently infers a visual reason or changes the accepted meaning of intentional silence requires owner authorization.

Acceptance separation:

- Objective media validation: passed.
- Continuous-duration/external execution validation: passed for this 65.28-second case.
- Semantic schedule validation: failed.
- Preview availability: passed; the artifact is retained for owner inspection.
- Full-resolution export: not run, correctly pending owner review.
- Owner quality acceptance: pending and cannot cure the schedule defect by itself.
- Final build acceptance: `BLOCKED/REOPEN`.

Current limitations established by the live run:

- Source intake remains deliberately limited to positive-duration videos no longer than 30 minutes.
- Provider work remains bounded per unit: at most 30 seconds per speech segment, eight manifest sections per visual request, 120 seconds per editorial video window, one initial TTS request per speech segment, and two plan-correction turns per explicit action. These limits scale by adding ordered work units; they do not cap final output duration.
- A version currently allows at most eight saved narration drafts.
- Gemini generated-audio word alignment is best-effort. When exact local validation is unavailable, captions are phrase-timed, not word-perfect.
- Provider latency, quota, availability, and quality drift on outputs longer than a few minutes remain external constraints; the app cannot remove them.
- Exact provider usage cannot be displayed when the Gemini response omits usage metadata.
- One operation runs at a time, and full-resolution export remains a separate human-approved action.

Rollback/readiness:

- The feature commit is not merged. Local and remote `main` remain at `b627770`.
- The live preview and sanitized failure evidence remain in ignored runtime storage; code rollback must not delete them.
- A correction requires a refreshed frozen candidate, deterministic regression coverage, and a newly authorized live rerun because the approved single external run has been consumed.

Review result: **BLOCKED/REOPEN.** Do not call the product duration-agnostic or merge the feature candidate until scheduled audio coverage is truthful and a refreshed real run passes owner review.

Owner direction:

- Fully review every project rule that binds output or processing to a limited timeframe.
- Keep Gemini as the narration voice rather than switching to another TTS provider/model for timestamp support.
- Use the drift-protection Phase 00 grounding, Phase 01 planning, and Phase 03 build prompts to structure the correction.
- Preserve the existing Git/GitHub recovery point so a failed candidate can be rejected without losing the known-good application.

Planning actions completed:

- [x] Reread `AGENTS.md`, `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and this complete progress record in the mandatory order.
- [x] Read the three owner-selected drift-protection prompts.
- [x] Verified the clean public baseline at commit `b627770` and created the isolated `duration-agnostic-gemini-plan` branch; `main` was not changed.
- [x] Audited active source, schemas, prompts, tests, public documents, runtime failure evidence, provider limits, and operational timeouts.
- [x] Revalidated the current official Gemini TTS and Interactions documentation. Gemini TTS returns audio without documented generated-word timestamps; transcription timestamp configuration applies to speech recognition. Google warns that output quality may drift beyond a few minutes and recommends smaller transcript chunks.
- [x] Created initial `v0.1` grounding, implementation-plan, and build-contract candidates.
- [x] At the owner's direction, embedded the complete Phase 03 build prompt verbatim in every planning document, kept the original drift-protection file as the named authoritative source, and froze `GB-DA-001-v0.2`, `DAIP-001-v0.2`, and `DABC-001-v0.2`.
- [x] The owner then stated “once you do that you can start,” approving `GB-DA-001-v0.2`, `OC-01` through `OC-05`, the corresponding plan, and Phase A governing-document propagation. This approval does not bypass the documented phase/build gates.

Material verified findings:

- Selection, manual review, and editorial revision actively enforce 20–60 seconds.
- Narration actively requires exactly four 9–11-second/17–19-word beats plus opening, closing, and 1.25-second gap gates.
- Script, audio, word-count, frame-manifest, TTS-request, usage-history, and saved-draft schema limits prevent longer treatments even if the 20–60 validators are removed.
- The 120-second editorial context and eight-frame manifest must become bounded request windows that collectively cover the complete output.
- Full-transcript selection prompts and full-candidate 4-fps framing analysis are additional duration-correlated scaling risks; they require bounded ordered evidence/work units rather than one opaque long operation.
- Fixed 900-second whole-operation FFmpeg/transcription/render limits can become hidden long-output failures and require work-unit scaling; short per-unit timeouts, retry limits, and polling backoff remain necessary safety controls.
- The reported 1.4-second failure is a computed interval from the previous PCM buffer end to the next scheduled segment start, not a delay between displayed text and audible speech.
- Narration time canonicalization currently guesses absolute versus relative time from numeric range and can shift valid source timestamps.
- The failed correction artifact does not retain the actual measured audio durations needed to reconstruct the exact gate decision.
- When generated-audio word alignment is unavailable, the current caption fallback estimates word timing by evenly dividing a segment by script position; the new contract prohibits presenting that estimate as exact word synchronization.

No runtime code, dependency, source video, project JSON, generated media, API key, provider resource, server, or public branch was changed by this planning pass.

Next gate:

- [x] Add the accepted baseline as the first mandatory read.
- [ ] Propagate its decisions to `SCOPE.md` and every dependent governing/public document.
- Complete the required context recheck and build-entry record.
- Runtime implementation remains blocked until that documentation gate and the build-entry record pass.

Result: The correction is now structured as a reversible, Gemini-voice-preserving, duration-agnostic candidate rather than a narrow timeout or 40-second patch.

### Phase DA-A Completion and DA-B Build Entry — 2026-07-28

Status: DA-A complete; DA-B timebase/persistence contract work authorized.

Completed propagation:

- [x] Made approved `GROUNDING-BASELINE.md` the first mandatory project read.
- [x] Updated `SCOPE.md` first, then `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, README/operator guidance, the historical cleanup-plan status, and this progress record.
- [x] Preserved old fixed-duration statements only where they truthfully describe historical evidence or the currently committed runtime. Every such public statement says the duration-agnostic correction is not delivered yet.
- [x] Kept provider window, request, retry, and timeout limits as bounded internal safety controls while prohibiting them from capping final output.
- [x] Kept Gemini as the only synthetic voice and described Faster Whisper solely as optional post-generation alignment.
- [x] Verified the complete Phase 03 prompt is embedded verbatim in `GROUNDING-BASELINE.md`, `DURATION-AGNOSTIC-IMPLEMENTATION-PLAN.md`, and `DURATION-AGNOSTIC-BUILD-CONTRACT.md`.

Checks and evidence:

- `rg` across governing/public Markdown found old 20–60/four-beat/1.25/eight/120/900 language only in explicitly labeled historical/current-runtime facts, negative tests, or bounded per-window/per-unit safeguards.
- `git diff --check` passed.
- Branch, local `main`, and `origin/main` all resolve to rollback commit `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- The working tree contains only the approved documentation changes and three new planning documents; no runtime source, tests, dependency files, media, local project data, secret, server, or provider resource changed during DA-A.
- Official Gemini documentation was revalidated on 2026-07-28: TTS is text-in/audio-out, has a 32k context window, warns that outputs longer than a few minutes may drift, and recommends smaller chunks. Interactions word timestamps are documented for speech-recognition transcription, not generated TTS audio.

### DA-A Context Recheck

- [x] Rechecked `GB-DA-001-v0.2`, the original owner instructions, and approved `OC-01` through `OC-05`.
- [x] Reread the mandatory project documents and the active/prior `BUILD_PLAN.md` phases.
- [x] Reread the editorial/audio/caption contract and all earlier completion/context evidence.
- [x] Compared every propagated change with the approved goal, non-goals, source/privacy boundaries, and rollback requirement.
- [x] Confirmed no new provider, dependency, process, page, route family, database, queue, publishing path, voice model, or unrelated deferred work was authorized.

DA-B exact success scenario: provider narration timings are explicitly candidate-relative; a source interval `2–52` with a segment `1–12` maps locally to source `3–14`; mixed or missing timebases fail; existing absolute-time records remain readable without mutation; and a failed timing gate persists exact sanitized PCM/audible/scheduled measurements.

DA-B permitted components: `models.py`, `narration.py`, existing serialization readers, and focused tests only. Selection duration behavior, Gemini voice/model, rendering, UI, dependencies, and existing artifacts must not change in this slice.

DA-B acceptance evidence: focused timebase/model/legacy-read/failure-record tests, full regression suite, compile check, dependency diff, source/prior-artifact preservation check, and a complete diff review against `DABC-001-v0.2`.

### Phase DA-B Completion Record — 2026-07-28

Status: Complete; Phase DA-C duration-gate removal is the next exact subtask.

Implemented:

- [x] Added versioned narration-plan and frame-manifest schema fields with backward defaults. Existing records missing those fields load as legacy schema 1 and are not rewritten merely by reading.
- [x] Added one strict provider plan timebase. New Gemini narration/director and correction wire schemas require `schema_version: 2` and `timebase: candidate_relative`.
- [x] Removed numeric-range guessing from `_canonicalize_timed_evidence`. Candidate-relative values convert locally by adding the immutable revision source start; legacy source-absolute records pass through unchanged.
- [x] Added exact PCM duration, nonzero audible bounds, candidate-relative scheduled bounds, and truthful alignment status to new measured narration records.
- [x] Versioned narration correction records to schema 2 and persisted sanitized timing measurements before a pacing correction.
- [x] Kept local alignment explicitly `available_unvalidated` or `unavailable`; this phase does not pretend it has exact generated-text alignment and does not change Gemini PCM.
- [x] Versioned newly created frame manifests without changing their current extraction/section behavior; scalable manifest windows remain DA-D.

Files changed:

- `src/resono_clipper/models.py` — backward-readable version/timebase and measured-timing fields.
- `src/resono_clipper/narration.py` — strict provider timebase, deterministic conversion, measurement, alignment-state, and correction-evidence persistence.
- `src/resono_clipper/frame_manifest.py` — new manifests declare schema version 2; legacy manifests remain readable.
- `tests/test_narration.py` — nonzero offset, provider timebase rejection, legacy read, measurement, and failure-record coverage.

Evidence:

- `./.venv/bin/pytest -q tests/test_narration.py tests/test_quality.py` — 19 passed.
- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -vv -x` — 98 passed, with only the existing FastAPI/Starlette TestClient deprecation warning.
- An earlier chained quiet test invocation stalled without test output inside the sandbox and was interrupted. Re-running the identical complete suite verbosely finished in 5.46 seconds with all 98 tests passing; no repeatable test hang exists.
- `git diff --check` passed; `requirements.txt` and dependency declarations have no diff.
- Repository status contains no `work/`, `outputs/`, media, project-state, secret, or prior-artifact change.

Decisions:

- Keep `source_absolute` only as an explicit legacy/read-normalized state. It is never accepted from a new provider response.
- Record alignment availability without calling it validated. Exact word choreography remains gated until DA-E adds generated-text/alignment validation.
- Defer explicit intentional-silence records to DA-E because adding a fake silence value to the fixed-beat schema would misrepresent current behavior.

### DA-B Context Recheck

- [x] Reread the approved baseline, scope, DA-A/DA-B plan, technical/editorial/acceptance contracts, and prior completion evidence.
- [x] Compared the runtime diff with `DABC-001-v0.2`; the change is limited to timebase/persistence contracts and focused tests.
- [x] Confirmed selection/revision duration rules, fixed beat structure, Gemini voice/model, renderer behavior, UI, routes, and dependencies did not change in DA-B.
- [x] Confirmed backward reading is additive and no source or historical artifact is rewritten.
- [x] Confirmed no new provider, dependency, service, process, screen, storage system, or unrelated feature was added.

Result: The 1.4-second-gap class of failure can now retain the measurements needed to explain it, and nonzero source offsets no longer depend on an ambiguous numeric heuristic. DA-C may now remove only the universal final-output duration gates.

### Phase DA-C Completion Record — 2026-07-28

Status: Complete; Phase DA-D scalable visual/editorial evidence is the next exact subtask.

Implemented:

- [x] Removed the 20–60-second constants and prompt/error rules from Gemini selection, deterministic candidate correction, local boundary review, and editorial revision validation.
- [x] Retained finite, positive, ordered, contiguous, source-contained validation; speech candidates still snap to real words, visual-only candidates retain validated Gemini timestamps, and overlap deduplication remains.
- [x] Changed the selection prompt to make duration an evidence/outcome decision and explicitly allow the complete source.
- [x] Added deterministic verbatim transcript evidence compaction: long transcripts use evenly distributed ordered windows spanning the full source rather than one arbitrarily large prompt or an invented summary.
- [x] Removed the fixed 10,000-character locally assembled candidate-transcript cap so a valid long spoken candidate does not fail after selection.
- [x] Kept the candidate reason as the source-specific duration/completeness rationale; no new speculative score or field was added.
- [x] Updated public operator language to report the partial correction honestly. Fixed narration/context/render scaling remains explicitly pending.

Files changed:

- `src/resono_clipper/select.py` and `tests/test_selection.py`
- `src/resono_clipper/review.py` and `tests/test_preview.py`
- `src/resono_clipper/revise.py` and `tests/test_revise.py`
- `src/resono_clipper/models.py` — removed only the locally assembled candidate-transcript character ceiling.
- README/operator documentation and governing progress/plan records.

Evidence:

- Focused selection/review/revision run: 45 passed.
- Full `./.venv/bin/pytest -vv -x`: 111 passed in 5.54 seconds; only the existing TestClient deprecation warning remains.
- Python compile, JavaScript syntax, and `git diff --check` passed.
- Deterministic visual-source candidates pass at 5, 19, 65, 130, and 1,800 seconds.
- Manual review adjustments pass at 5, 19, and 65 seconds.
- Direct editorial validation passes at 5, 65, and 130 seconds.
- A 1,300-word spoken fixture proves timestamped prompt evidence spans opening through closing within the fixed evidence-line budget and the full locally assembled candidate transcript may exceed the former 10,000-character cap.
- Non-finite candidate timing is rejected rather than clamped into a valid-looking range.
- `rg` finds no active `MIN_CLIP`, `MAX_CLIP`, or 20–60 rule in runtime source/tests/UI.

### DA-C Context Recheck

- [x] Rechecked the approved baseline, scope, DA-A through DA-C plan, technical/editorial/acceptance contracts, and earlier completion evidence.
- [x] Confirmed this phase changed only output eligibility/prompt evidence and retained source/evidence/contiguity/word-snap/overlap safety.
- [x] Confirmed Gemini selection remains mandatory and no fixed local candidate fallback was added.
- [x] Confirmed narration structure, TTS, manifest extraction, context proxying, rendering, routes, UI screens, dependencies, source files, and prior artifacts were not changed.
- [x] Confirmed no provider, service, framework, queue, database, publisher, or unrelated feature was added.

Result: Selection, manual boundary review, and editorial revision no longer impose a universal output duration. The remaining blockers are complete bounded visual/context coverage, semantic narration, and duration-scaled local processing.

### Phase DA-D Completion and Review Record — 2026-07-28

Status: Complete after internal self-review; Phase DA-E semantic narration is the next exact subtask.

Implemented:

- [x] Removed the global eight-section manifest ceiling. New schema-v2 manifests retain meaningful local visual changes and insert as many coverage sections as the complete interval requires.
- [x] Allowed a truthful one-section manifest for a short positive interval while preserving ordered stable IDs, exact source/candidate time mapping, source hash, contiguous coverage, and safe local frame paths.
- [x] Added deterministic manifest windows of at most eight images with a one-section overlap. Validation reconstructs the exact expected sequence and rejects missing, duplicate, reordered, foreign-hash, or altered windows.
- [x] Changed long Gemini narration planning into independent bounded visual-window analyses followed by a text-only plan request built from locally validated results; no prior Gemini interaction is durable evidence.
- [x] Changed post-render image critique to the same bounded complete manifest traversal and deterministic local aggregation.
- [x] Replaced the whole-context 120-second editorial rejection with deterministic overlapping video windows no longer than 120 seconds.
- [x] Corrected the first review implementation so each editorial video window is one independent provider request; multiple bounded files are never combined into one effectively unbounded video request.
- [x] Added per-window source hash/version/window identity and evidence-range validation, per-file remote cleanup, aggregated usage, durable proxy-path lists, and exact API/browser disclosure.
- [x] Bounded narration and editorial transcript prompt evidence with deterministic verbatim samples spanning opening through closing rather than repeating an unbounded transcript.
- [x] Updated the existing page’s disclosure text only; no page, screen, service, provider, framework, dependency, database, queue, or publishing behavior was added.

Review-gate findings:

- High: multi-proxy single editorial request — corrected to independent window requests.
- High: unbounded/repeated long transcript prompt — corrected to bounded full-timeline evidence.
- High: quality critic still sent all manifest images — corrected to bounded windows.
- Medium: one-section manifest was structurally impossible — corrected.
- Medium: aggregation prompt growth near provider context capacity — compacted and bounded.
- Medium: browser disclosure still claimed one small context — corrected to exact ordered ranges.

Evidence:

- Full deterministic suite: `./.venv/bin/pytest -vv -x` — 126 passed in 5.76 seconds; only the existing TestClient deprecation warning remains.
- `./.venv/bin/python -m compileall -q src tests` passed.
- `node --check src/resono_clipper/static/app.js` passed.
- `git diff --check` passed.
- Requirements, environment example, and launcher diffs are empty.
- 136-second/17-section fixture: three bounded 8/8/3 image requests covering the full interval.
- 250-second editorial fixture: 10–130, 125–245, and 240–260 windows, all at or below 120 seconds.
- Long service fixture: 10–150 context is routed through independent 10–130 and 125–150 provider requests and persists both local proxy paths.
- Restart reconstruction produces byte-equivalent validated window identities from the saved manifest JSON.
- Missing/duplicate/reordered/hash-mismatch and foreign/out-of-range provider evidence fail.
- Internal self-review contract and trace are recorded as `DA-D-RG-001` in `DURATION-AGNOSTIC-BUILD-CONTRACT.md`.
- The `understand-diff` review produced `.understand-anything/diff-overlay.json` for optional local dashboard inspection; it does not affect runtime or the Git candidate.

### DA-D Context Recheck

- [x] Rechecked the approved grounding, scope, DA-A through DA-D plan, technical/editorial/acceptance contracts, earlier phase evidence, and the owner’s Phase 02 anti-drift review prompt.
- [x] Confirmed eight images and 120 seconds remain only per-request safety limits and cannot reject a complete output.
- [x] Confirmed every aggregation is reconstructed from local source hashes, timecodes, manifests, notes, and provider results validated against those local identities.
- [x] Confirmed sources and prior rendered outputs are preserved and remote Gemini files are cleanup-only temporary state.
- [x] Confirmed fixed narration beats, TTS request budgets, audio-duration fields, gap gates, and render/operation scaling were not laundered as DA-D completion; they remain explicit DA-E/DA-F work.
- [x] Confirmed no new dependency or out-of-scope product capability entered the candidate.

Result: Complete visual/editorial evidence can now exceed eight sections and 120 seconds through bounded, validated, restart-reconstructible work units. Semantic narration is still fixed-duration and is not claimed complete.

### Phase DA-E Completion and Review Record — 2026-07-28

Status: Complete after deterministic review; Phase DA-F bounded local processing and timeout scaling is the next exact subtask.

Implemented:

- [x] Replaced the four fixed-beat provider contract with schema-version-3 semantic intervals. New provider plans declare candidate-relative time and contain a variable ordered sequence of `speech` and `intentional_silence`.
- [x] Required exact zero-to-candidate-end coverage. Any overlap or uncovered interval fails regardless of its length; no opening, closing, total-word, total-character, or global silence-gap quota remains.
- [x] Required every intentional-silence interval to contain no speech/caption/audio claim and to include a nonblank reason, visible action, and exact manifest-section evidence.
- [x] Retained the historical `beats` JSON field and default `speech` kind so old fixed-plan records remain readable without rewriting them.
- [x] Removed the eight-segment and eight-TTS-usage persistence ceilings plus the 120-second draft-audio ceiling. Each speech segment remains a bounded maximum-30-second Gemini TTS work unit.
- [x] Changed request accounting from a fixed eight-call draft ceiling to one disclosed request per speech work unit per plan attempt. The existing two-turn plan-repair cap remains.
- [x] Cached exact returned Gemini PCM by text, voice, and delivery; intentional silence makes no TTS request. Empty/all-silent PCM, segment overrun, or explicit budget exhaustion fails before rendering.
- [x] Removed local FFmpeg `atempo` mutation of Gemini voice PCM after review. Scheduling now measures and preserves the exact decoded Gemini samples or rejects an overrun; the source is never stretched.
- [x] Composed one exact candidate-length PCM buffer locally. Speech occupies validated offsets, explicit silence remains zero-filled, and every speech/silence schedule is persisted.
- [x] Changed Faster Whisper use to optional validation only: exact token order is checked independently inside every speech interval, any observed word inside intentional silence fails validation, and only `available_validated` permits word choreography.
- [x] Replaced the old evenly divided word-timestamp fallback with one phrase event spanning the measured speech interval. Unvalidated `word_sequence` can no longer fabricate per-word timing.
- [x] Updated the existing disclosure and timing details to describe complete bounded visual windows, work-scaled speech requests, exact reuse, and explicit silence. No page or route family was added.

Deterministic evidence:

- Short, approximately 65-second, and 130-second fixtures use 1, 3, and 6 speech segments respectively and compose buffers of exactly the candidate duration.
- A speech/silence/speech fixture makes exactly two TTS calls, persists the four-second silence schedule, and leaves those samples zero-filled in the candidate-length WAV.
- Any positive gap or overlap fails; an intentional silence without visible justification fails.
- Empty PCM, all-silent PCM, TTS segment overflow, explicit work-budget exhaustion, script/segment mismatch, and unknown/missing provider timebase fail.
- Unchanged speech PCM is reused across a correction attempt; legacy source-absolute/fixed-beat payloads still load unchanged.
- Exact generated-word order passes as `available_validated`; one mismatched word becomes `unavailable`, and missing validation renders one measured phrase rather than invented word events.
- Focused narration/model/API suite: 33 passed.
- Full deterministic suite: 132 passed in 10.27 seconds with only the existing FastAPI/Starlette TestClient deprecation warning.
- Python compilation, JavaScript syntax, and `git diff --check` passed.
- Requirements, environment example, launcher, provider set, process count, page count, and persistence technology are unchanged.

Review findings and dispositions:

- `DA-E-RG-F01` — **High, corrected.** The old schema imposed four beats, 9–11 seconds, 17–19 words, eight TTS calls, and 120 seconds of persisted audio. These final-output limits were removed; only bounded per-speech work remains.
- `DA-E-RG-F02` — **High, corrected.** The old renderer invented word timing when ASR alignment was missing. The fallback is now a single measured phrase; exact word mode requires per-segment token validation.
- `DA-E-RG-F03` — **Medium, corrected.** The first semantic implementation still ran Gemini PCM through local `atempo` before measurement. Review removed that mutation so voice samples are exact and reusable.
- `DA-E-RG-F04` — **Medium, corrected.** Whole-script token equality alone could have accepted words assigned to the wrong speech interval. Validation now checks each interval independently and rejects words observed inside intentional silence.
- `DA-E-RG-F05` — **Medium, corrected.** The disclosure still described a fixed total TTS budget. It now states the exact per-speech-segment allowance and reuse behavior.

### DA-E Context Recheck

- [x] Rechecked `GB-DA-001-v0.2`, `SCOPE.md`, DA-A through DA-E, the complete editorial/audio/caption contracts, all earlier completion evidence, and the Phase 02 anti-drift review requirements.
- [x] Confirmed Gemini remains the only synthetic voice; Faster Whisper performs local validation and never generates or alters voice audio.
- [x] Confirmed timebase conversion, source hash, complete manifest mapping, evidence containment, strict JSON, local FFmpeg execution, source preservation, versioned artifacts, one-operation lock, and human approval remain intact.
- [x] Confirmed per-speech 30-second work units, two plan corrections, and the 30-minute source maximum are safety bounds, not final-output duration gates.
- [x] Confirmed framing/render/transcription/proxy whole-operation timeouts were not misrepresented as fixed in DA-E; their DA-F work remains open.
- [x] Confirmed no provider, model, dependency, service, process, screen, database, queue, publishing path, generated music, voice clone, or unrelated feature was added.

Result: New narration plans no longer encode an approximately 40-second format. Gemini speech is generated in bounded semantic chunks, explicit silence is first-class, exact PCM is preserved and measured, and complete local composition scales with the validated candidate duration. The live run remains intentionally deferred until DA-F/DA-G deterministic gates pass.

## 2026-07-28 — Duration-Agnostic Phase DA-F: bounded local work and scaled safety limits

Status: Complete after deterministic implementation and internal review; Phase DA-G integration/compatibility is the next exact subtask.

Exact scope:

- Convert candidate-length scene/face work into observable bounded units without changing the two permitted framing outcomes.
- Remove fixed whole-operation media deadlines that could reject healthy long work while retaining hard safety ceilings for stalled units.
- Make current work, heartbeat, cancellation, retry, atomic publication, and source/output integrity explicit.

Implementation and evidence:

- [x] Scene/face analysis now partitions each candidate into consecutive windows of at most 30 seconds. Each completed window persists its exact range, completed/total counts, current candidate, and heartbeat through the existing `active_operation`.
- [x] The existing `tracked_crop` eligibility and mandatory `fit_blur` fallback are unchanged. Any unreliable scene/window still selects the safe fallback for the complete candidate.
- [x] Preview and full-resolution FFmpeg limits now scale from the candidate duration at 8× and 12× respectively, with a 120-second minimum and six-hour hard ceiling.
- [x] Local audio extraction scales at 2× source duration; selection/editorial proxy creation scales at 4×. Gemini remote-file processing scales at 2× source duration from a 300-second minimum to a one-hour ceiling.
- [x] ffprobe remains a separate short validation unit and now verifies exact expected media duration within 0.10 seconds before the temporary file is atomically published.
- [x] The single operation lock remains unchanged. A durable `cancel_requested` flag stops between framing, analysis, candidate, or narration speech units; the current unit finishes safely and retry continues from saved work.
- [x] A retry reuses already validated candidate preview artifacts and does not rerender or overwrite them.
- [x] The browser exposes one contextual `Stop after this step` action on the existing page; it does not create a screen, worker, queue, or parallel job.
- [x] Source hash verification before/after approved export and non-overwriting versioned outputs remain active.
- [x] Deterministic coverage includes 130-second five-window framing, cancellation before the next window, a healthy render with a timeout above the former 900 seconds, a simulated stalled unit with temporary cleanup, incorrect-duration rejection before publication, resume from a validated preview, durable legacy-safe operation fields, cancel API behavior, and source/prior-output integrity.

Review findings and dispositions:

- `DA-F-RG-F01` — **High, corrected.** Preview, export, transcription extraction, and proxy creation used one fixed 900-second deadline regardless of media length. Each now uses a documented duration/work-scaled ceiling.
- `DA-F-RG-F02` — **High, corrected.** Candidate face analysis was one opaque 4-fps pass. It now reports and persists consecutive 30-second window progress and observes cancellation between windows.
- `DA-F-RG-F03` — **High, corrected.** A nonempty FFmpeg output with correct codecs/dimensions could be published without verifying that it covered the requested interval. Expected duration is now checked before atomic replacement.
- `DA-F-RG-F04` — **Medium, corrected.** Restart could resume only at the stage boundary and unnecessarily repeat already published candidate previews. Validated candidate artifacts now form the safe retry boundary.
- `DA-F-RG-F05` — **Medium, corrected.** There was no user-visible cooperative stop for the long local operation. Cancellation is now a durable request, preserves completed work, and becomes retryable after the current bounded unit.
- `DA-F-RG-F06` — **Low, corrected.** The cancellation API initially accepted an already stopped retryable operation. It now rejects that stale request and directs the user to retry.

Validation:

- Full deterministic suite: 141 passed in 5.85 seconds with only the existing FastAPI/Starlette TestClient deprecation warning.
- Python compilation, JavaScript syntax, and diff whitespace checks passed.
- Dependency, environment example, launcher, provider, process, page, database, queue, and publishing-path diffs remain empty.
- The duration audit found no active universal output cap. Remaining numeric limits are the owner-approved 1,800-second source maximum or bounded per-request/per-window/per-segment safety controls whose complete ordered union covers the output.

### DA-F Context Recheck

- [x] Rechecked `GB-DA-001-v0.2`, `SCOPE.md`, DA-A through DA-F, the complete editorial/audio/caption contracts, all earlier DA completion evidence, and the Phase 02 anti-drift review requirements.
- [x] Confirmed framing still has only `tracked_crop` and `fit_blur`; no layout engine, active-speaker switching, generated visual, or other feature was added.
- [x] Confirmed work-scaled limits can terminate a genuinely stalled unit but cannot reject an output merely for being longer than 20, 40, 60, 120, or the former 900-second wall-clock deadline.
- [x] Confirmed atomic JSON/media publication, source hashes, versioned prior artifacts, one-process/one-operation execution, retry, and human approval remain intact.
- [x] Confirmed no provider, model, dependency, service, process, screen, database, external queue, publishing path, or unrelated feature was added.

Result: DA-F passed. Long local work is observable, stoppable at safe unit boundaries, retryable from validated artifacts, and governed by work-scaled safety limits rather than a universal output timeframe.

## 2026-07-28 — Duration-Agnostic Phase DA-G: integration, compatibility, and user-directed continuity gate

Status: Complete after deterministic review. Phase DA-H owner-authorized real acceptance is the next exact subtask.

Owner instruction recheck:

- The owner required the saved approximately 65-second video to remain one continuous video and directed the implementation to reread the saved conversation and approved plans before continuing.
- The saved structured brief says `Keep as a single continuous video (do not slice into 40-second clips)`, permits only optional light edge trimming, and guides a full-length approximately 60–65-second output.
- `GB-DA-001-v0.2`, `DAIP-001-v0.2`, and `DABC-001-v0.2` independently require the real acceptance case to remain one continuous selected output.

Integration findings and corrections:

- `DA-G-RG-F01` — **Critical, corrected.** The original generic prompt asked for “excerpts” and did not make the saved one-video/no-slicing instruction controlling. An explicit saved continuity instruction now requires exactly one contiguous candidate; multiple returned clips fail locally.
- `DA-G-RG-F02` — **Critical, corrected before freeze.** The first review correction overreached by requiring an exact `0..source_duration` candidate. The owner rejected that universal endpoint rule because selection must remain dependent on what each user wants and this plan permits justified edge trimming. The exact-endpoint rule and its tests were removed.
- The corrected prompt tells Gemini to preserve the complete user-requested informative sequence, permits only genuinely necessary setup/stopping trim at the source edges with a visible reason, and prohibits a preset duration.
- Local validation enforces the user-requested output count and contiguity, plus the existing finite source-contained boundaries. It does not invent semantic endpoints or impose a numeric definition of “light.”
- Wrong-but-well-formed counterexamples prove that generic “continuous explanation” wording or “do not cut words at speech boundaries” does not activate the one-output policy.
- The original failed project and its source, preview, interview, correction record, and ledger remain unchanged. The real acceptance will use a separate local acceptance project/candidate so the failed evidence is preserved.

Deterministic integration evidence:

- [x] 5-, 19-, 65-, 130-, and 1,800-second source-contained selection fixtures pass.
- [x] A maximum 1,800-second/225-section manifest survives JSON reconstruction and is covered completely by ordered bounded windows of no more than eight sections.
- [x] Candidate-relative timing maps a nonzero source offset exactly; missing/unknown timebases fail and legacy absolute records load unchanged.
- [x] Variable speech counts, explicit silence, exact candidate-length PCM, alignment mismatch fallback, missing/reordered long windows, healthy long render, stalled render cleanup, cancel, retry, wrong-duration rejection, and source/output integrity cases pass.
- [x] Full deterministic suite: 146 passed in 5.78 seconds with only the existing FastAPI/Starlette TestClient deprecation warning.
- [x] Python compilation, JavaScript syntax, diff whitespace, dependency/config/launcher diff, credential/private-key scan, and machine-path scan pass.
- [x] `main` and `origin/main` both remain at rollback commit `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- [x] `.env`, `work/`, `outputs/`, and `.venv/` remain ignored; no runtime media or private project state is in the tracked candidate.

### DA-G Context Recheck

- [x] Reread the approved grounding baseline, implementation plan, build contract, complete saved owner conversation/brief, Phase 02 anti-drift prompt, governing scope, active/earlier phases, editorial contract, and earlier duration-correction evidence.
- [x] Confirmed internal provider/framing/TTS windows never become separate output clips; the renderer still consumes one complete contiguous candidate and produces one complete preview/output.
- [x] Confirmed the saved one-continuous-output instruction now controls provider cardinality and has an independent local no-splitting gate, without forcing exact full-source endpoints.
- [x] Confirmed no new provider, voice, dependency, service, process, screen, database, queue, publisher, music path, timeline editor, or unrelated capability was added.
- [x] Confirmed the original failed run and all pre-correction artifacts remain untouched for comparison.

Result: DA-G passed. The deterministic candidate follows each saved user goal: this project requests one continuous video with only justified edge trimming, while other projects may request multiple highlights or different boundaries. The only remaining product acceptance step is the already authorized real approximately 65-second Gemini director/TTS run followed by owner review.

## 2026-07-27 — Zero-length Whisper timestamp correction and public update

Status: Complete locally — implementation, real-project validation, context recheck, and public-repository audit passed; user-authorized commit/push is the remaining delivery action.

User report: `Local transcription returned invalid word timestamps. Retry the transcription.`

Diagnosis:

- The newest project source is a valid 30.733-second MOV with a 30.728-second audio stream.
- Its retained local PCM WAV is valid and 30.742 seconds long.
- A replay with the cached local `small.en` Faster Whisper model produced one nonblank two-character word at exactly `14.96–14.96`, followed by another valid word at `14.96–15.12`.
- Every other returned segment and word interval was valid. The source-duration-minimum correction did not cause this failure.
- The adapter currently constructs each strict `TranscriptWord` independently, so it rejects the zero-length word before it can use the adjacent valid interval to repair the boundary.

Exact Phase 2 subtask: deterministically split the following valid word interval between an observed exact zero-length word and that following word, preserving both tokens and strict monotonic ordering. Missing, negative, reversed, blank, or irreparable timings must still fail.

The user also explicitly requested that the README disclose the current hard duration contracts and that the reviewed changes be committed and pushed to the existing GitHub repository. The public README will state that source selection/editorial revision currently enforce 20–60 seconds and timed narration currently requires exactly four 9–11-second beats, producing an approximately 40-second treatment.

Documents updated before implementation: `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, and this record. This is a Phase 2 correctness fix plus truthful release documentation; it adds no dependency, service, provider action, media upload, new duration policy, or new product capability.

Implemented and validated:

- [x] Added a narrow adapter repair for an exact zero-length word. When it shares the following valid word's start, their positive interval is split at its midpoint; when the following word begins later, that later start becomes the zero-length word's end.
- [x] Both words and their text remain present. Strict Pydantic validation still rejects reversed, missing, negative, blank, non-monotonic, and irreparable timing.
- [x] Added direct regression tests reproducing `14.96–14.96` followed by `14.96–15.12`, and proving a reversed `1.8–1.2` word still fails.
- [x] Retried only the retained real project's local transcription service. It made no Gemini call.
- [x] The real retry completed `ready` with 10 segments, 64 words, and zero nonpositive word intervals; its source hash remains unchanged and its temporary WAV was removed after success.
- [x] Added a prominent README `Known duration limitation` section stating that selection and editorial revision enforce 20–60 seconds and timed narration requires exactly four 9–11-second beats, biasing those drafts toward approximately 40 seconds.
- [x] `./.venv/bin/pytest -vv -x` — **94 passed** in 6.48 seconds; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- [x] Python compilation and JavaScript syntax validation passed.
- [x] `git diff --check` passed; the change set contains only the intake correction, transcription repair, regression tests, and their governing/public documentation.
- [x] `.env`, `work/`, and `outputs/` remain ignored and absent from the tracked tree.
- [x] Credential-pattern and private-development-identifier scans of the prospective tracked update found no match.

### Zero-Length Timestamp Correction Context Recheck

- [x] Reread `SCOPE.md` after implementation and confirmed that local word-timestamp transcription remains mandatory, while source intake accepts any positive duration up to 30 minutes.
- [x] Rechecked Phases 0–2, the source-minimum correction, and the zero-length timestamp correction in `BUILD_PLAN.md`.
- [x] Rechecked the Phase 0–2 completion evidence and context records in this file. Project isolation, atomic persistence, source preservation, strict transcript validation, and the mandatory Gemini workflow remain unchanged.
- [x] Confirmed the repair applies only when an exact zero-length word has a deterministic adjacent positive interval. Missing, negative, reversed, blank, non-monotonic, and irreparable timings still fail.
- [x] Confirmed the fix adds no dependency, service, provider call, screen, setting, renderer behavior, queue, database, framework, or publishing capability.
- [x] Confirmed the README describes the current implementation truthfully: source intake has no minimum, while candidate selection and editorial revision still enforce 20–60 seconds and the four 9–11-second narration beats bias narrated drafts toward approximately 40 seconds.
- [x] Re-ran the complete automated, syntax, Git-diff, exclusion, credential, and private-identifier checks before staging.

Result: The real Faster Whisper edge case now produces a valid, strictly ordered local transcript without weakening rejection of genuinely invalid timestamps. The repository update is limited to the approved fixes and truthful duration documentation.

## 2026-07-27 — Source-video minimum removal

Status: Complete — implemented, validated, and running locally.

User approval: “change the 1-30 minute block. why is there a minimum? there shouldnt be”.

Old scope: Intake required every source video to be at least 60 seconds and described support as `1–30 minutes`.

New scope: Any readable MP4, MOV, or MKV with a positive duration may enter the existing workflow, up to the unchanged 30-minute maximum. The interface must say `up to 30 minutes` and must not imply a lower bound.

Reason: The one-minute floor is not technically required and unnecessarily prevents already-short source videos from using the same local workflow.

Exact in-scope subtask: the user-approved Phase 1 source-minimum correction in `BUILD_PLAN.md`. It changes only source eligibility, intake copy, documentation, and validation tests. It adds no dependency, service, screen, setting, AI action, render behavior, or external integration.

Duration-agnosticity audit finding: the current backend separately enforces 20–60-second selected excerpts, 20–60-second editorial revisions, and exactly four 9–11-second narration beats. Those rules materially bias generated drafts toward roughly 40 seconds. The user correctly identified that the product is not yet duration-agnostic end to end. This intake correction will not silently rewrite those cross-phase contracts; they require one consistent, explicitly approved selection/revision/narration policy and corresponding validators/tests.

Documents updated before runtime changes: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, and this record.

Implemented:

- [x] Removed the 60-second lower bound from `media.py`.
- [x] Retained strict rejection for nonpositive duration and the existing 1,800-second maximum.
- [x] Replaced the live `one to thirty minutes` block with `up to thirty minutes`.
- [x] Updated the public installation guide and current document review statement.
- [x] Replaced the old 59.9-second rejection test with a valid 0.25-second intake test.
- [x] Added explicit rejection coverage for `0`, `-0.1`, and `1800.1` seconds.

Validation:

- `./.venv/bin/pytest -q tests/test_media.py` — **8 passed**.
- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -vv -x` — **92 passed**; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- An earlier quiet full-suite invocation produced no progress output and was interrupted after several minutes; the immediately repeated verbose suite completed all 92 tests in 5.57 seconds.
- Restarted the idle local Video Studio instance on `http://127.0.0.1:8766`; `GET /` returns HTTP 200 and serves the new `up to thirty minutes` copy.

### Source-Minimum Removal Context Recheck

- [x] Reread `SCOPE.md` after implementation and confirmed that any positive-duration supported source is now eligible while the 30-minute maximum remains unchanged.
- [x] Rechecked Phases 0–1 and the source-minimum correction in `BUILD_PLAN.md`; the work changes only the already-existing intake validator, intake copy, public documentation, and intake tests.
- [x] Rechecked the Phase 0/1 completion evidence and later source-preservation records in this file. Project isolation, atomic JSON, source hashing, visual-only support, and the mandatory AI workflow remain unchanged.
- [x] Compared the implementation with the goal, in-scope list, explicit non-goals, and simplicity constraints. It adds no dependency, process, service, framework, database, queue, setting, screen, provider action, media treatment, or publishing path.
- [x] Confirmed selection and editorial behavior were not silently changed: the current 20–60-second excerpt validators and fixed four-beat narration contract remain present and are explicitly reported as the next duration-agnosticity decision.
- [x] Re-ran focused intake, syntax, and complete automated checks; all 92 tests pass.

Result: Source intake no longer has an arbitrary one-minute floor. Any valid positive-duration video up to 30 minutes can create a project, while the still-fixed output-duration contracts remain honestly identified for a separate product correction.

## 2026-07-27 — Public README application snapshot

Status: Captured and validated for the public README.

User request: add at least one real application snapshot to the README.

Implemented:

- [x] Captured the actual running `ReSono Labs Video Studio` home page at 1440×560.
- [x] Cropped the capture above the saved-project library so no private project name, source filename, status, video, transcript, or generated artifact is visible.
- [x] Added `docs/images/resono-labs-video-studio-home.png` and displayed it directly below the README title.
- [x] Visually inspected the final PNG; it contains only the branded header, local status, product message, and `New video` action.
- [x] Scanned PNG strings/metadata for Gemini-key text, private source filenames, cloud-project identifiers, and workstation paths; no match.
- [x] Validated the README image path and all other local Markdown links.

Evidence:

- PNG: 1440×560 RGB, 64,880 bytes.
- SHA-256: `3dcac3a3c9b98169ce6cf4f8b3a09925cc49d13fcc92a05114cc09a42036e346`.
- Application code did not change; the immediately preceding full suite remains **89 passed** with Python and JavaScript syntax checks passing.
- GitHub repository visibility was verified as `PUBLIC`, with `main` as its default branch.

Result: The public README now shows the real product without exposing any local project or credential data.

## 2026-07-27 — Initial GitHub publication authorization

Status: Complete — the audited initial commit was pushed to the user-supplied remote and independently verified.

User authorization: “make sure its clean and my api key doesnt go up” followed by the exact SSH destination `git@github.com:ReSono-Labs/ReSono-Labs-Video-Studio.git`.

Exact in-scope subtask: the user-approved initial GitHub publication correction in `SCOPE.md` and `BUILD_PLAN.md`. It permits one initial commit, configuring only the supplied remote, and pushing only the audited public tree. It does not permit `.env`, runtime/project data, a visibility change, CI, a release, a tag, hosted deployment, or an unreviewed later change.

Prepublication evidence:

- [x] `.env` exists locally for runtime use, is matched by the explicit `.gitignore` rule, and is absent from Git. Its value was neither printed nor read.
- [x] `.venv/`, `work/`, `outputs/`, caches, logs, local tool/editor state, and video/audio artifact classes remain ignored.
- [x] The exact prospective first commit remains the 57-file set recorded in the public-repository preparation entry below.
- [x] Credential-pattern scan across all 57 prospective files found no Gemini/Google, GitHub, OpenAI-style, Slack, AWS, or private-key-shaped value.
- [x] Private-identifier scan found no workstation path, prior source filename, cloud-project identifier, or private key label.
- [x] The only publishable `GEMINI_API_KEY=` assignments are obvious placeholders in `.env.example`, `README.md`, and `docs/INSTALL_AND_USE.md`; `run.sh` contains only parsing logic.
- [x] `./.venv/bin/pytest -q` passed: **89 passed**, with only the existing FastAPI/Starlette TestClient deprecation warning.
- [x] Python compilation, JavaScript syntax, and all local Markdown links passed.
- [x] `git ls-remote` reached the supplied SSH repository successfully and returned no refs, confirming an accessible empty destination.
- [x] The machine Git configuration contained a personal email, so the authenticated GitHub account's no-reply commit identity was selected to avoid publishing that email.
- [x] Before this publication step, Git still had no staged file, commit, configured remote, or push.

Post-publication evidence:

- [x] Created root commit `4779f5104c144ae10983089da7bbefab04c21a8c` (`Initial public release`) from the audited 57-file tree.
- [x] Configured only `git@github.com:ReSono-Labs/ReSono-Labs-Video-Studio.git`.
- [x] Pushed local `main` to `origin/main` and set the upstream.
- [x] `git ls-remote origin refs/heads/main` returned the exact local commit hash.
- [x] The committed-tree credential scan found no match; `.env` is absent from the tree and remains locally ignored.
- [x] GitHub reports <https://github.com/ReSono-Labs/ReSono-Labs-Video-Studio> as `PUBLIC` with `main` as its default branch.

Result: The initial public source tree is live at the approved GitHub destination. The local API key, runtime projects, media, outputs, caches, and personal commit email were not published.

## 2026-07-27 — ReSono Labs Video Studio product-label correction

Status: Complete — current branding and active AI instructions are destination-agnostic; the live server is serving the corrected label.

User approval: “if we have labeling, we should remove. but we keep the ReSono Labs branding” after selecting `ReSono Video Studio` as the broad product concept.

Exact in-scope subtask: the user-approved product-label correction recorded in `SCOPE.md` and `BUILD_PLAN.md`. This changes the current product name and removes social-only default language. It does not change routes, schemas, render behavior, dependencies, package imports, saved projects, source media, or publication state.

Implemented:

- [x] Standardized the public and live product name as `ReSono Labs Video Studio`.
- [x] Kept `ReSono Labs` visibly in the browser brand and home-page identity.
- [x] Updated browser title, home link accessibility label, header wordmark, and FastAPI application metadata.
- [x] Replaced the blank-request selection default with “Find the strongest self-contained moments for a clear, useful short video.”
- [x] Removed the universal social-video assumption from active selection, editorial revision, narration, correction, and quality-review instructions. Social video remains a valid user-selected outcome.
- [x] Updated current scope, build, technical, editorial, acceptance, README, and installation language from a social package to destination-specific video/distribution language.
- [x] Updated the prospective public clone-directory example to `ReSono-Labs-Video-Studio`.
- [x] Deliberately retained the internal `resono_clipper` Python package path to avoid an unrelated package migration and retained truthful historical references in this progress record and `WORKFLOW_CLEANUP_PLAN.md`.
- [x] Added a regression test proving that a blank selection request is destination-agnostic and does not contain the old `social clips` default.

Validation evidence:

- `./.venv/bin/pytest -q` — **89 passed**; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- Current product-label scan across the README, public guides, governing specifications, and active application source — no old `ReSono Video Studio`, `ReSono-Labs-Social-Videos`, social-video default, social-clips default, or social-package label remains.
- The one remaining `social video hook examples` string in `tests/test_editorial.py` is an intentional fixture proving that social video remains one supported user-selected research case; it is not a product label or default.
- Credential-pattern scan across the prospective repository — no match.
- Live `http://127.0.0.1:8765/` response — serves `ReSono Labs Video Studio` in the title, accessible home label, and visible brand without restarting the active server.
- Git still has no staged file, commit, configured remote, or push.

### Product-Label Correction Context Recheck

- [x] Reread the approved naming addition in `SCOPE.md` and confirmed this is a terminology/default correction, not a new feature.
- [x] Rechecked Phases 0–10D, the public-repository correction, the naming correction, and the renamed Phase 11 distribution-package plan in `BUILD_PLAN.md`.
- [x] Reread the affected current language in `EDITORIAL_PHASE_TWO.md`; its bounded context, evidence, research, TTS, human approval, and local-render boundaries are unchanged.
- [x] Rechecked prior completion/context evidence in this file and preserved historical names where changing them would falsify the development record.
- [x] Confirmed the label correction added no framework, service, screen, setting, dependency, provider capability, package migration, external write, or publishing behavior.
- [x] Confirmed the working backend remains intact: 89 tests and both syntax checks pass, the active server serves the new brand, and no source/project artifact was touched.

Result: The product is now consistently presented as `ReSono Labs Video Studio`, an AI-assisted video-production workflow for user-named outcomes. It no longer presents social video as the platform identity or default purpose.

## 2026-07-27 — Public repository preparation authorization

Status: Release preparation complete — PolyForm Noncommercial License 1.0.0 selected and added; nothing was staged, committed, connected to a remote, or uploaded.

User approval: “go ahead and do that” after reviewing the proposed safety, reproducibility, documentation, asset, clean-copy, and exact-file-list checks for a public GitHub repository.

Exact in-scope subtask: the user-approved public-repository preparation correction in `BUILD_PLAN.md`. This permits only Git hygiene, public-safe documentation, third-party attribution, secret/private-data auditing, license documentation after the user's explicit choice, and clean-copy validation. It does not authorize an application feature, runtime/dependency change, later license change, commit, remote, GitHub repository creation, push, release automation, or hosted deployment.

Entry findings:

- [x] The Git repository has no commits, no staged files, and no configured remote.
- [x] `.env`, `.venv/`, `work/`, `outputs/`, caches, logs, and video/audio artifacts are already ignored.
- [x] A credential-pattern scan of the prospective source/document set found no credential-shaped value; the real `.env` was deliberately excluded and not printed.
- [x] Public documentation contains machine/project-specific development identifiers that must be sanitized before the first commit.
- [x] The only distributable binary is the bundled MediaPipe BlazeFace Short Range detector; it requires a third-party notice.
- [x] Updated `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `ACCEPTANCE.md` before release-preparation implementation.

Completed release preparation:

- [x] Expanded `.gitignore` to cover the credential, runtime, media, cache, local-agent/editor, operating-system, and swap-file classes that must remain private.
- [x] Sanitized the public documents: removed the workstation path, private source filename/hash, local project IDs, API-key suffix, and Google cloud-project identifier while preserving the technical findings.
- [x] Updated `README.md` with Linux/Python/FFmpeg requirements, first-run setup, honest implemented/planned status, Gemini cost/privacy boundaries, stop/test instructions, a documentation map, untracked-data rules, and accurate noncommercial license terms.
- [x] Added focused public guides for installation/use, Gemini video/director/TTS model configuration, the actual three-voice/three-delivery TTS controls and safety limits, and safe repository handoff to a coding model.
- [x] Added `THIRD_PARTY_NOTICES.md` for the bundled MediaPipe BlazeFace Short Range model, including its path, upstream project/license, and local SHA-256.
- [x] Corrected the pinned PySceneDetect requirement from the obsolete warning-producing `scenedetect[opencv]==0.7.1` spelling to `scenedetect==0.7.1`. The same version installs its required `opencv-python` dependency; no package, runtime behavior, or application code changed.
- [x] Confirmed no example video, screenshot, transcript, project JSON, generated audio/video, font, or other private/unlicensed content is in the prospective file set.
- [x] Confirmed the existing repository still has no commit, staged file, remote, or push.
- [x] After the user selected “non commercial,” added the unmodified standard PolyForm Noncommercial License 1.0.0 and documented that this is source-available software whose commercial use requires separate permission.

Exact prospective first-commit file set — 57 files:

```text
.env.example
.gitignore
ACCEPTANCE.md
AGENTS.md
BUILD_PLAN.md
DOCUMENT_REVIEW.md
EDITORIAL_PHASE_TWO.md
LICENSE
PROGRESS.md
README.md
SCOPE.md
TECHNICAL_SPEC.md
THIRD_PARTY_NOTICES.md
WORKFLOW_CLEANUP_PLAN.md
docs/DEVELOPING_WITH_A_CODING_MODEL.md
docs/GEMINI_AND_TTS.md
docs/INSTALL_AND_USE.md
pytest.ini
requirements.txt
run.sh
src/resono_clipper/__init__.py
src/resono_clipper/app.py
src/resono_clipper/assets/blaze_face_short_range.tflite
src/resono_clipper/captions.py
src/resono_clipper/config.py
src/resono_clipper/editorial.py
src/resono_clipper/frame_manifest.py
src/resono_clipper/interview.py
src/resono_clipper/media.py
src/resono_clipper/models.py
src/resono_clipper/narration.py
src/resono_clipper/projects.py
src/resono_clipper/quality.py
src/resono_clipper/reframe.py
src/resono_clipper/render.py
src/resono_clipper/review.py
src/resono_clipper/revise.py
src/resono_clipper/select.py
src/resono_clipper/static/app.js
src/resono_clipper/static/index.html
src/resono_clipper/static/styles.css
src/resono_clipper/transcribe.py
tests/__init__.py
tests/conftest.py
tests/test_api.py
tests/test_draft_queue.py
tests/test_editorial.py
tests/test_interview.py
tests/test_media.py
tests/test_models.py
tests/test_narration.py
tests/test_preview.py
tests/test_projects.py
tests/test_quality.py
tests/test_revise.py
tests/test_selection.py
tests/test_transcribe.py
```

Validation evidence:

- Official PolyForm raw license text at `polyformproject/polyform-licenses` tag `1.0.0` was reviewed before adding `LICENSE`; no project-specific restriction or custom legal language was added.
- Credential-pattern scan across the prospective source/document set — no Google, GitHub, OpenAI-style, Slack, AWS, or private-key pattern found. The ignored `.env` was excluded and never printed.
- Private-identifier scan — no workstation absolute path, original project ID, private source filename/hash, key suffix, or cloud-project identifier remains.
- `git check-ignore` — confirmed `.env`, `.venv/`, `work/`, `outputs/`, Python/test caches, logs, and media artifacts resolve to explicit ignore rules.
- Fresh Python 3.11 virtual environment in a clean temporary copy — every pinned requirement installed successfully without using the repository `.venv`.
- Clean-copy `python -m compileall -q src tests` — passed.
- Clean-copy `node --check src/resono_clipper/static/app.js` — passed.
- Clean-copy `pytest -q` — **88 passed**; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Clean-copy local Markdown link validation — passed for the README, governing documents, installation/use guide, Gemini/TTS guide, coding-model guide, and third-party notice.
- Clean-copy Uvicorn startup without `GEMINI_API_KEY` — application startup completed and bound to a temporary localhost port; no provider call ran.
- Working-copy `pytest -q` — **88 passed** with the same existing warning; JavaScript syntax check passed.
- Post-license working-copy `pytest -q` — **88 passed** with the same existing warning; Python compilation and JavaScript syntax checks passed.
- Post-license local Markdown link validation — passed across all 14 Markdown files, including `README.md`, `LICENSE` references, the coding-model guide, and the third-party notice.
- Post-license prospective-set scan — **57 files**, with no credential-shaped value, private workstation path, or private cloud-project identifier detected.
- Post-license Git state — no commit, staged file, configured remote, or push.

Remaining publication decision: the project license is now resolved as PolyForm Noncommercial License 1.0.0. Nothing will be committed or uploaded until the user separately authorizes the actual commit, remote, and push.

### Public Repository Preparation Context Recheck

- [x] Reread `SCOPE.md` after implementation and confirmed every change is repository-only release hygiene explicitly authorized on 2026-07-27.
- [x] Rechecked Phases 0–10D and the public-repository correction in `BUILD_PLAN.md`; no later product phase or unchecked application feature was implemented to make the release look more complete.
- [x] Reread `EDITORIAL_PHASE_TWO.md`; the public guides preserve the same bounded provider context, local durable memory, optional narration, no-cloning/no-music rules, and human approval boundary.
- [x] Rechecked prior completion/context evidence in this file. The release work preserves all source/project artifacts, API routes, model contracts, one-operation locking, TTS budgets, renderer behavior, and existing acceptance status.
- [x] Compared the prospective file set with the goal, in-scope list, explicit non-goals, and simplicity constraints. It contains no new framework, service, database, queue, container, CI system, hosted deployment, account, publishing path, or runtime capability.
- [x] Confirmed the only dependency-file correction keeps the same PySceneDetect package/version while removing an obsolete extra-name warning; clean installation and all 88 tests passed afterward.
- [x] Confirmed the final 57-file prospective commit set has no detected credential/private-key pattern, private development identifier, ignored runtime data, or un-attributed binary asset.
- [x] Confirmed the standard PolyForm Noncommercial License 1.0.0 matches the user's noncommercial choice and that Git still has no commit, staged file, remote, or push.
- [x] Rechecked the public-release correction against `SCOPE.md`, Phases 0–10D and the correction in `BUILD_PLAN.md`, `EDITORIAL_PHASE_TWO.md`, and prior progress evidence after the license addition. The change affects repository permission/documentation only and does not alter application behavior, AI contracts, editorial behavior, dependencies, runtime state, or publication state.

Result: The repository is a tested, documented, secret-scanned, noncommercial public-release candidate. A new user can install and use it, configure the Gemini video/director/TTS models, understand the real TTS controls, and hand the code safely to a coding model. The license decision is resolved; committing and publishing remain separately unauthorized.

## 2026-07-27 — Phase 10D UX acceptance correction

Status: Implemented, validated, and running locally; user acceptance of the revised navigation remains pending.

User finding: The prior three-view cleanup still exposed internal pipeline state, reused `clip` for raw excerpts and generated videos, placed direction/results/detail on one long Step 3 page, and did not provide stable Back/Next orientation. The user explicitly authorized correcting the full UX while preserving the working backend.

Exact in-scope subtask: Phase 10D user-acceptance correction for the required focused, plain-language flow and results-first resume destination. This is a frontend information-architecture correction inside the existing one-page application, not a new feature phase.

Implemented:

- [x] Added one persistent four-stage project path: `Plan` → `Select moments` → `Create drafts` → `Review & export`.
- [x] Replaced the changing analysis/navigation button with two stable actions: `Analyze source video` before analysis and `Continue to source selections` after previews exist.
- [x] Defined Step 2 as raw source excerpts and replaced ambiguous labels with `Select this moment`, `Skip this moment`, `Decide later`, and `Continue with N selected moments`.
- [x] Separated Step 3 draft setup from Step 4 results. Shared direction and the only creation action now live in draft setup; generated-video cards live only in results.
- [x] Added a separate generated-draft detail view with `Back to all drafts`, exact script/audio/video, optional one-time quality review, request-changes controls, approval, and download.
- [x] Removed the duplicate `Create remaining drafts`, global `Project plan`, `Review clips`, `Review result`, and prominent `Refresh projects` controls.
- [x] Corrected the Assisted layout defect that placed the shared-direction card inside an Advanced-only grid. Assisted now shows the required shared direction and one creation action; only source comparison and precise controls remain hidden.
- [x] Replaced generic `Ready` with stage-specific state such as `Source moments ready to select`, `Ready to create video drafts`, and `Video drafts ready to review`.
- [x] Preserved every existing API route, project file, queue, Gemini contract, TTS call budget, FFmpeg path, source artifact, review gate, and approval/export behavior.
- [x] Updated the main README and static API assertions to document and protect the revised user-facing object names and stages.

Validation:

- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/python -m compileall -q src tests` — passed.
- `./.venv/bin/pytest -q tests/test_api.py` — 7 passed.
- `./.venv/bin/pytest -q` — **88 passed**; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- Headless Chrome live navigation on project `example-project-a` verified: resume → Step 4 results; `Open generated draft` → generated-draft detail; `Back to all drafts` → Step 4; numbered Step 3/2/1 controls → draft setup/source selection/plan. No navigation action made an AI or render request.
- Desktop `1365×900` and phone `390×844` captures verified the results hierarchy, four-stage orientation, responsive stacking, and one generated-draft action per result card.
- The idle server was restarted once onto the validated build. `GET /` returns HTTP 200; preserved project `example-project-a` remains `review`, has no active operation, and retains three candidates plus three selected editorial candidates.

### Phase 10D UX Acceptance Correction Context Recheck

- [x] Reread `SCOPE.md` after implementation and confirmed that the correction serves the approved assisted workflow, local-only project model, and results-first resume requirement.
- [x] Rechecked Phases 0–10D in `BUILD_PLAN.md`, including the Phase 5 review controls, Phase 8 focused handoff, Phase 9 approval boundary, Phase 10 narration safeguards, and every Phase 10D simplification requirement.
- [x] Reread `EDITORIAL_PHASE_TWO.md` completely. The revised interface still distinguishes source moments, generated drafts, explicit provider actions, human review, and approval-only full-resolution export.
- [x] Rechecked the prior phase completion evidence and Context Rechecks in this file, including source preservation, visual-only behavior, local revision lineage, one-operation locking, bounded Gemini/TTS behavior, and the earlier focused-workspace corrections.
- [x] Compared the implementation against the goal, in-scope list, non-goals, and simplicity constraints. The result remains one local Python process and one vanilla page with local JSON; it adds no screen, service, framework, dependency, account, database, publishing path, or speculative capability.
- [x] Confirmed the correction changed only the existing HTML/CSS/JavaScript presentation, its static assertions, `README.md`, and this progress record. It did not change an API route, model, prompt, media artifact, source file, queue contract, TTS budget, FFmpeg path, or review/export rule.
- [x] Re-ran the complete automated suite and live desktop/phone navigation checks before restarting the idle server onto the validated build.

Result: The project now presents one stable four-stage path, names raw source excerpts separately from generated drafts, keeps setup/results/detail in distinct views, and resumes at the truthful unfinished or results stage. The backend and all existing project artifacts remain intact. User acceptance of the revised live flow is still pending.

## 2026-07-27 — Phase 10D workflow cleanup implementation

Status: Implementation complete and running locally; user review of the revised flow remains the acceptance gate.

- [x] Made the planning conversation source-aware, added explicit URL Context/Google Search consent with saved citations, and added a strict extraction fallback so natural chat is not rejected by optional plan bookkeeping.
- [x] Removed the six-candidate quota and verified seven valid non-overlapping candidates survive deterministic correction.
- [x] Replaced the three-click analysis chain with one background analysis operation, durable stage milestones/heartbeats, resumable completed stages, bounded polling backoff, and automatic Step 2 navigation.
- [x] Simplified clip review to one clip and one decision panel at a time. Desktop keeps the decision beside the video; phone puts the decision before the tall video. Timing remains collapsed.
- [x] Replaced the default per-clip direction loop with one shared direction and an explicit Advanced override.
- [x] Replaced the browser-memory draft loop with `POST /api/projects/{id}/editorial/drafts` and a durable `draft_queue` in `project.json`. Kept clips run sequentially under the existing one-operation lock; one failure is saved on that clip and does not discard the others.
- [x] Added truthful per-clip results and removed `Create remaining drafts` when nothing remains. Existing results now expose `Request changes`; precise correction controls remain hidden until that action.
- [x] Kept three allow-listed built-in voices. Removed the hidden TTS reread, added exact text/voice/delivery reuse inside a draft, and added a visible eight-request ceiling without changing the validated local timing/render path.
- [x] Added sanitized typed Gemini failure records for planning, selection, and narration. Records contain only operation/candidate/model/status/category/retry data, never a key, prompt, payload, raw response, or provider reasoning.
- [x] Completed the visual hierarchy pass using the actual saved project at 1365×900 and 390×844. Removed the duplicate resume banner, global New video button, and global Advanced button; moved the analysis action to the top of Current plan; made the product title destination-agnostic; collapsed secondary plan detail; and corrected mobile stacking/overflow.
- [x] Reviewed primary interface guidance: W3C form simplicity/feedback/focus/status guidance and USWDS/GOV.UK button/step guidance. Kept the existing three headings instead of adding another stepper or navigation system.
- [x] Updated `README.md` to map the landing page, upload goal, planning, analysis, clip review, durable draft creation, results, approval/export, local files, provider boundaries, voice budget, and security behavior.
- [x] Restarted the idle local server with the validated build at `http://127.0.0.1:8765`; the preserved real project reopened directly at its results overview.
- [x] Security scan found no Google/GitHub/Slack/AWS/private-key pattern outside the ignored `.env`; `.env` remains mode `600`, `.env.example` contains only a placeholder, and `.gitignore` excludes `.env`, local work/output media, caches, virtual environments, logs, and video/audio artifacts.
- [x] Initialized the cleaned directory as a local Git repository on branch `main`. No files were staged or committed, no remote was configured, and nothing was uploaded.
- [x] Validation: Python compilation passed; JavaScript syntax passed; full automated suite passed with **88 tests** and only the existing FastAPI/Starlette TestClient deprecation warning.
- [ ] User acceptance of the revised live flow remains pending; the public-repository license is now PolyForm Noncommercial License 1.0.0.

## 2026-07-27 — Workflow cleanup implementation authorization

- [x] Created `WORKFLOW_CLEANUP_PLAN.md` as the durable record of the user-led page audit, confirmed defects, planned Google Search and URL inspection, cleanup order, and final acceptance checks.
- [x] Recorded the user's earlier instruction not to begin cleanup implementation or restart the platform until the remaining pages were inspected.
- [x] Received explicit approval on 2026-07-27 to implement the consolidated cleanup, including user-controlled Gemini web research and bounded built-in TTS voice controls.
- [x] Confirmed the active real draft render finished and the project returned to `review` before implementation; no restart was performed.
- [x] Re-read the governing documents in the mandatory order before implementation.
- [x] Updated `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, `WORKFLOW_CLEANUP_PLAN.md`, and this record before runtime changes.
- [x] Completed source-aware planning, explicit URL/Search research with citations, and reliable visible-plan reconciliation.

## 2026-07-27 — User-approved adaptive workflow correction

- [ ] Active subtask: Phase 10D adaptive planning and workflow simplification.
- [x] Re-read `AGENTS.md`, `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and all earlier completion/context notes in this file before implementation.
- [x] Audited the live interface and source routes. Confirmed the circular-flow causes: project-wide narration completion is presented as clip state; `Create social draft` silently performs the same direction save as `Save direction`; reopening Phase Two selects the first kept clip; draft results exist only beneath the selected clip form; and there is no all-results overview.
- [x] Recorded the user's approved scope expansion in `SCOPE.md` before code changes.
- [x] Reviewed current primary guidance from TikTok, YouTube, Meta, LinkedIn, W3C, and Gemini documentation. The implementation will use a compact outcome library and evidence-based recommendations, not claims of guaranteed virality.
- [x] Recorded the assisted/advanced presentation decision: assisted is default, Gemini may recommend advanced controls, and only the user may reveal them.
- [x] Corrected the interview boundary after a real Gemini reply failed the original full-response schema: visible chat is now natural text, optional brief bookkeeping cannot fail the turn, and the bounded saved conversation remains downstream strategy context even when the brief update is ignored.
- [x] Added retry protection so resending the last unanswered interview message after a provider failure does not duplicate that message in the saved transcript.
- [x] Validated the correction: Python compilation and JavaScript syntax checks passed; the complete automated suite passed with `81 passed` and only the existing FastAPI/Starlette TestClient deprecation warning.
- [ ] Implement, test, document, and complete the required context recheck.

This is the live record of implementation status. Update it during work; never reconstruct progress from memory.

## Overall Status

- Current phase: User-approved duration-agnostic Gemini correction, Phase DA-A — governing-document propagation and build-entry preparation.
- Current state: Focused Phase 1 review, explicit Phase 2 handoff, saved local requests, bounded Gemini editorial planning, local improved-preview rendering, a separately versioned Gemini creative-director/natural-voice path, screenshot-only planning/critique, deterministic caption choreography, and a locally tested self-correction/learning record are implemented. The prior `narration-1` final remains preserved; no later draft has been approved or exported.
- Next authorized work: finish Phase DA-A contradiction/diff checks, record the exact DA-B build-entry gate, then implement the duration-agnostic correction in Phases DA-B through DA-G. The real approximately 65-second Gemini/TTS acceptance in DA-H requires a separate explicit external-call authorization after deterministic checks pass.
- Active blocker: None. Runtime edits remain procedurally gated until DA-A and the DA-B build-entry record pass.

## Project-Local Gemini Key Startup Correction — 2026-07-27

User report: Gemini clip selection repeatedly failed with `Set GEMINI_API_KEY before requesting Gemini clip suggestions`, even though a key had previously been configured outside the repository.

Root cause: `.env` was already ignored by Git, but `run.sh` never read it. The application therefore received a Gemini key only when the launching shell happened to export it. A server restart from an ordinary shell silently lost that process-only configuration.

Correction:

- [x] Recovered the existing key without printing or recording its value.
- [x] Created the ignored project-local `.env` with owner-only `600` permissions.
- [x] Updated `run.sh` to read only `GEMINI_API_KEY` from `.env` when the parent process has not already supplied it.
- [x] Kept `.env` non-executable: startup parses the one allowed variable and never sources arbitrary shell content.
- [x] Added a credential-free `.env.example` and documented project-local setup in `README.md`.
- [x] Restarted the default server and verified from the host process environment that the variable name is present; the value was not displayed.
- [x] Verified `http://127.0.0.1:8765/` returns HTTP 200 after restart.
- [x] Ran the complete automated suite: `74 passed`; only the existing FastAPI/Starlette TestClient deprecation warning remains.
- [x] Moved the old broadly readable plaintext key file to the recoverable desktop Trash after validating the new project-local copy.
- [x] Scanned the application repository outside ignored runtime files and found no key-like value outside `.env`.

Security result: no key value was written to source code, `project.json`, documentation, logs, browser storage, or a tracked example file. The real `.env` remains ignored by Git.

## Project Home and Focused Creative Workspace Scope Change — 2026-07-24

User approval: The user explicitly directed the video application to match the established ReSono Browser Voice/Emergency business theme, open on a clear `New video` or saved-project choice, and replace the technically fragmented controls with a simple per-clip creative workflow: playback, audience, narration direction, on-screen-text direction, and one run action.

Old scope: The local page resumed a project only when its opaque URL was already known. Its focused review correction was valid, but the Phase 2 surface still exposed separate technical actions and settings rather than presenting the existing creative pipeline as one understandable clip workspace.

New scope: The one vanilla local page may begin with a small local project home and use the shared ReSono dark surface/gradient visual language. It may list safe project summaries and allow one project to be reopened. Inside a selected project, it may provide a focused detail workspace that saves per-candidate audience/narration/text direction locally and maps one clear run action onto the already-scoped narration or editorial-preview routes. Existing operation locking, provider disclosures, review/approval gates, project files, and local artifact lineage remain unchanged.

Reason: A non-editor must be able to understand what a clip is, give Gemini useful creative direction, run it, move to the next clip, and later resume the project without knowing URLs or technical pipeline terms.

Documents updated before implementation: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, and `PROGRESS.md`.

Plan impact: This authorizes only the planned UI correction, safe local project summary endpoint, and local saved direction needed by that view. It does not authorize a dashboard, project search/filtering, bulk actions, accounts, a framework, queue, parallel rendering, new AI model, new prompt contract, effects system, music, publishing, or any change to selection/TTS/quality/render safety.

### UI Correction Entry Context Recheck

- [x] Reread `SCOPE.md` and confirmed that a small local project home and a focused creative workspace directly serve the primary user story and do not become a dashboard.
- [x] Reread the affected Phase 5, 8, 9, and 10 requirements in `BUILD_PLAN.md`; existing provider/render actions remain separate and user-triggered.
- [x] Reread `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, and `ACCEPTANCE.md`; the change remains one vanilla page/process with a single-operation lock and local durable records.
- [x] Reread all prior completion notes, including the current real three-clip batch, caption choreography, active-session self-correction, no-audio rules, and deferred crop refinement.
- [x] Inspected the Browser Voice and Emergency codebases for their shared visual system: dark midnight surfaces, restrained cyan/blue gradient, soft borders, rounded controls, clear status chips, and responsive shell behavior. No code, package, framework, navigation system, or service will be copied.
- [x] Confirmed the active implementation subtask is documented in the 2026-07-24 user-approved correction under Phase 5, before source or AI behavior is touched.

## Project Home and Focused Creative Workspace Implementation Record — 2026-07-24

Status: Complete — local UI/API correction validated; existing AI/render behavior preserved.

Completed subtasks:

- [x] Applied the established ReSono visual language with the same midnight surface hierarchy, restrained blue/cyan/green accents, soft borders, rounded controls, plain status badges, and responsive behavior. The Social Videos page remains a direct vanilla HTML/CSS/JavaScript implementation, not a copied Browser Voice/Emergency frontend.
- [x] Added the first local view: `New video` or a saved-project card. Cards contain only the source name, last activity, plain status, known clip/creative-review count, and one `Open project` action.
- [x] Added the safe `GET /api/projects` resume-picker route and a direct newest-first local `ProjectStore.list_projects()` method. It exposes no source paths, hashes, transcripts, prompts, secrets, usage aggregation, search, filtering, or cross-project analytics.
- [x] Rebuilt the saved-project experience as a focused selected-clip workspace: candidate playback, optional original reference, audience, Add narration, Add on-screen text, plain direction fields, a single `Create social draft` action, and a collapsed precise-change/visual-only path.
- [x] Added `editorial/creative-directions.json` as optional local per-candidate direction persistence. Saving it makes no Gemini, web-research, TTS, FFmpeg, or render call. The existing narration request now receives the saved audience, narration direction, and text direction only when the user clicks the existing draft action.
- [x] Preserved the one-operation lock and existing routes. The UI reports one truthful state (`Ready`, `Planning your video`, `Rendering your draft`, `Needs attention`, or `Draft ready`); it does not offer unsafe parallel local renders.
- [x] Preserved project URLs, existing candidates, notes, narration drafts, quality records, approval paths, artifacts, and source files. The real project remains in `review`; no draft was started, edited, approved, re-rendered, or exported by this correction.

Files changed:

- `src/resono_clipper/static/index.html`, `styles.css`, and `app.js` — new project home, shared ReSono dark visual language, focused clip workspace, and plain-language local flow.
- `src/resono_clipper/projects.py`, `models.py`, `editorial.py`, and `app.py` — safe project summaries and local per-candidate creative-direction records only.
- `src/resono_clipper/narration.py` — forwards the already-saved user direction into the existing bounded narration prompt; it does not add a provider capability or alter the validator/renderer contract.
- `tests/test_projects.py` and `tests/test_api.py` — safe newest-first project summary, project-home route, and local creative-direction persistence coverage.
- `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, `README.md`, `DOCUMENT_REVIEW.md`, and this record — updated before or with implementation to describe the exact actual behavior.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -q` — **73 passed**; the only output is the pre-existing FastAPI/Starlette TestClient deprecation warning.
- The default local server was restarted while the real project was idle, preserving its configured environment without recording a secret. `GET /api/projects` returns the two local project summaries; direct project and direction reads work on the real project.
- Browser inspection at 1440px and 390px used the live local page. The desktop and phone views show the project picker, one unambiguous opening action, a selected clip beside its creative direction, correctly stacked phone controls, no overlapping buttons, and no flashing/polling redraw during idle review.
- The initially discovered false `Saved` indicator for an unsaved direction was corrected before completion: the backend now returns `updated_at: null` until a user explicitly saves a direction, and the live page accurately displays `Not saved`.

### UI Correction Completion Context Recheck

- [x] Reread `SCOPE.md`, including the new limited project-home scope, user-control rules, local-only boundary, and explicit non-goals.
- [x] Reread all applicable prior phases in `BUILD_PLAN.md`, the new 2026-07-24 correction, and the complete `EDITORIAL_PHASE_TWO.md` contract. The correction maps into existing explicit draft actions; it does not combine navigation with a provider call.
- [x] Reread `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, and the earlier completion evidence in `PROGRESS.md`; the one-process/one-operation rule, durable ledger, source preservation, provider disclosure, review-before-export, and no-dashboard restrictions remain intact.
- [x] Compared the implementation against the shared ReSono reference UI. Only visual language and small-screen behavior were carried forward; no React code, routing system, framework, package, account system, or service was added.
- [x] Confirmed the only new persistent file is a strictly validated optional local creative-direction record. A read returns a default without writing it; an explicit save is the only write; a save cannot trigger AI, audio, web research, or rendering.
- [x] Confirmed no selection timestamp, Gemini model choice, frame manifest, narration beat, caption choreography, quality loop, TTS, FFmpeg command, source hash, crop behavior, approval rule, social connection, publishing path, or external capability changed.
- [x] Confirmed the live real project remains `review` and no media source/output artifact was modified by the UI correction.

Result: A non-editor can now begin with the correct decision—new work or existing project—then steer one selected clip in plain language and intentionally run the already-built social-draft workflow. The surface is visually consistent with ReSono without growing into a dashboard or changing the AI/video pipeline.

## Timed Narration Scope Change — 2026-07-23

User approval: “gemini must visually inspect the frames, understand what is being shown on the screen, then come up with the audio. timing is everything” and “audio should not finish way before video. that doesnt flow.”

Old scope: A natural narration draft could leave breathing room in the selected clip and did not render narration-linked visual captions for visual-only source video.

New scope: The focused Phase 10B1 treatment requires a bounded Gemini visual beat plan, end-to-end narration coverage, beat-aligned clean captions, local timing validation, and a separately versioned review draft.

Reason: The approved 17.92-second voice test over a 40-second source proved the TTS path but did not meet the required visual/audio flow standard.

Documents updated: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `PROGRESS.md`.

Plan impact: Only the documented 10B1 treatment is active. The broad agent loop, arbitrary effects, external editors/MCP, music, voice cloning, publication, and autonomous delivery remain out of scope.

## Phase 10B1 Live Validation — 2026-07-23

Context recheck before implementation:

- [x] Reread `SCOPE.md`, including the single-user, local-first goal and the no-drift rule.
- [x] Reread the Phase 10A record and the new 10B1 requirements in `BUILD_PLAN.md`.
- [x] Reread the narration contract in `TECHNICAL_SPEC.md`; no general-purpose editor, music, cloned voice, publishing, or uncontrolled MCP access was added.

Implemented and validated:

- [x] The Gemini director contract now requires four source-timed 9–11 second narration beats, 17–19 spoken words per beat, screen-matched caption text, emphasis, and safe placement.
- [x] Local validation rejects late starts, early endings, gaps above 1.25 seconds, overlaps, unsupported captions, or audio that cannot fit its corresponding visible interval.
- [x] Each beat receives one Gemini built-in TTS reading, with at most one measured re-read and only a bounded pitch-preserving local timing correction.
- [x] The renderer creates a separate versioned WAV, ASS caption track, and vertical review preview; it does not overwrite the earlier narration final.
- [x] Automated checks passed: `66 passed` (plus the pre-existing FastAPI/Starlette deprecation warning), Python compile, and JavaScript syntax check.

Real user-authorized run:

- Project/candidate/version: `example-project-b` / `clip-01` / `clip-01-v2`, source interval 168.00–208.00 seconds.
- Draft: `narration-2`, created `2026-07-23T23:56:25Z`; app status returned to `review` with no error.
- Four actual narration durations: 9.829s, 9.853s, 9.160s, and 9.823s. They occupy 0.00–9.829s, 10.00–19.853s, 20.00–29.160s, and 30.00–39.823s of the 40.00-second clip. The final speech therefore reaches the final screen action instead of ending early.
- Artifacts: `work/example-project-b/editorial/narration/clip-01-v2-narration-2.wav`, `work/example-project-b/editorial/subtitles/clip-01-v2-narration-2.ass`, and `work/example-project-b/editorial/narration/clip-01-v2-narration-2.mp4`.
- Inspection: the preview is 540×960 H.264/AAC and exactly 40.00 seconds; four sampled frames confirm the captions track the sequential Review, item-list, Research, and item-detail screens. The new draft has not been approved or exported at full resolution.

No-drift result: this is a narrow, reviewable treatment draft only. No music, voice clone, B-roll, arbitrary editor tools, external publishing, social credentials, or autonomous delivery was introduced.

## Quality-Loop Scope Change — 2026-07-23

User authorization: Gemini should inspect the work, grade it for quality, identify why it failed, explain what it should have been instructed to do differently on the first attempt, and iterate toward an A-quality social draft. The first Gemini pass must also label each logical visual section by real frame and time so the critic can compare the plan to the rendered output without re-ingesting video.

Scope decision: The loop will create a durable source-frame/section manifest before the first Gemini plan, then judge only real matching screenshots extracted locally from the rendered preview—never fabricated test imagery and never either full video. It will preserve an observable critique/lesson record rather than private Gemini reasoning. It continues until a strict image-quality threshold passes, with a six-attempt per-run safety ceiling to prevent runaway cost or a repeated bug; it never autonomously exports a final.

Documents updated: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `PROGRESS.md`. The mandatory 10B2 context recheck was completed before implementation. No implementation of broader function-calling/MCP control, generated visual assets, music, publishing, or automatic final approval is authorized by this change.

Implementation decision recorded: keep the existing one-time long-video Gemini analysis for initial clip discovery, because still frames cannot reliably establish a complete moment across a 1–30 minute source. From the user-selected short onward, replace repeated video upload with a local `editorial/frame-manifests/<version>.json` record and its source/render screenshots. The first editorial director gets up to eight source frames; later critics get only the output frames for changed/failed sections and a matching source frame only when necessary. Each record is keyed by version, section, source time, candidate time, and attempt so it can be reused weeks later without Gemini memory or re-ingestion.

## Phase 10B2 Implementation Record — 2026-07-24

Completed local implementation:

- [x] `frame_manifest.py` creates a versioned local frame manifest from the selected short, with opening/closing, local visual-change candidates, coverage samples, exact source/candidate times, safe relative image paths, and a maximum of eight sections.
- [x] Rapid UI transitions are merged: a source section must be roughly three seconds or longer. This prevents meaningless half-second scene cuts from becoming an AI planning unit.
- [x] The new narration director sends inline JPEG screenshots from that manifest, not the selected video. Its strict Gemini response requires ordered `section_ids` and a visible-action label on every timed beat; local validation rejects an unknown, missing, out-of-order, or time-inconsistent section mapping.
- [x] The director’s visible-action labels are saved back into the local manifest for later quality review. New narration artifacts record the manifest path.
- [x] Generated narration is locally word-aligned with faster-whisper when available, so the refreshed clean caption renderer can advance short phrases at measured speech boundaries; it safely falls back to the approved beat headline if local alignment is unavailable.
- [x] `quality.py` provides an inline-image Gemini critic with high thinking, an A–F rubric, visible evidence/failure/impact/correction fields, a required reusable upfront instruction, local review JSON/frame artifacts, exact returned usage when present, and a six-attempt safety ceiling. It never submits a video file for quality review.
- [x] The simple local UI now has `Check and improve visual quality`, a plain-language grade, visible explanation of what failed/why/next change, and the reusable better-prompt lesson. It still requires human final-export approval.

Local validation:

- [x] `python -m compileall -q src tests`, `node --check src/resono_clipper/static/app.js`, and `pytest -q` passed: **68 passed**; only the existing FastAPI/Starlette test-client deprecation warning remains.
- [x] The actual `clip-01-v2` source was processed locally into `work/example-project-b/editorial/frame-manifests/clip-01-v2.json` and eight real source screenshots. Initial raw scene detection yielded half-second UI transitions; the extractor was corrected and rerun. Final section coverage is 168.000–172.925, 172.925–177.849, 177.849–182.774, 182.774–187.698, 187.698–193.050, 193.050–196.850, 196.850–203.268, and 203.268–208.000 seconds. Visual inspection confirmed the flow from analysis, review, research, and item-detail screens through closing.
- [x] Local server restarted onto this code at `127.0.0.1:8765`.

Live external validation — 2026-07-24:

- [x] `narration-3` was created by a real Gemini image-only director request using the eight persisted local source screenshots; its 40-second local WAV, ASS track, and 540×960 H.264/AAC preview were created without sending the source video. The saved beat plan contains the ordered real section IDs and visible-action labels.
- [x] The first real image-only critic run inspected real screenshots extracted from that preview and saved a C review identifying top-caption/header collision. It generated a new `narration-4` from saved local source-frame context; the second real screenshot critique saved a C review identifying bottom-control collision. The rubric, visible evidence, correction, and reusable upstream instruction are stored locally under `editorial/quality/clip-01-v2/`.
- [x] The old two-placement caption limitation was discovered through that real loop, not assumed. The in-progress third legacy retry was stopped before it completed because the user replaced its fixed/sparse-caption premise with model-directed caption choreography. The partial, unsaved `narration-5` render is not a draft and does not alter prior artifacts.
- [ ] The new choreography contract has passed local tests but has not yet completed its own live Gemini/direct-render validation.

## Model-Directed Caption Choreography — 2026-07-24

User direction: do not reduce social text to a fixed “always on” or “always sparse” rule. Gemini must decide whether a visible moment needs no text, an exact phrase while spoken, a one-word-at-a-time sequence, or a phrase held through that beat’s audio. Local code must execute that decision deterministically and remove text when its declared display interval ends.

Implementation record:

- [x] Added validated `caption_mode` values: `none`, `phrase`, `word_sequence`, and `hold_to_beat_end`.
- [x] Added exact contiguous spoken-phrase validation. A non-empty caption must be a 3–9-word contiguous phrase from its own beat; an empty caption must use `none`.
- [x] The ASS renderer now uses local generated-voice word timing for the exact chosen phrase. It emits no event for `none`, individual word events for `word_sequence`, measured phrase boundaries for `phrase`, and a measured phrase start through that beat’s audio end for `hold_to_beat_end`. Its fallback uses deterministic script-word position; it never silently holds a caption for a whole beat.
- [x] Corrected the quality-loop status transition so a future retry loop remains visibly `analyzing / quality` between its narration renders and later screenshot critiques.
- [x] `pytest -q` passed: **71 passed**; only the existing FastAPI/Starlette deprecation warning remains.

Model decision: retain `gemini-3.6-flash` as the current creative-director baseline. The name “Pro” is not treated as proof of a better social plan. A challenger such as `gemini-3.1-pro-preview` may be measured on the same saved frame manifest only if its validated render/critique result justifies its higher cost and preview-risk. Gemini TTS and all rendering remain separate, bounded stages.

## Active-Session Plan-Gate Learning Loop — 2026-07-24

User direction: a model failure is valuable only if the system learns from it. Gemini must receive the exact local gate failure in the same active session, explain why the original plan failed, state what an upfront prompt should have said, return a complete improved plan, and save that learning locally for later work.

Implementation record:

- [x] The initial screenshot-only planning interaction now retains its interaction ID in memory only for the active user-started run. A failed plan validator or measured TTS pacing gate continues it with `previous_interaction_id`, so the original source screenshots and plan are already context and are not sent again.
- [x] A correction response is strict JSON: concise `failure_explanation`, one `reusable_prompt_instruction`, and a complete replacement plan. Hidden reasoning, provider thought signatures, and provider interaction IDs are never requested or written locally.
- [x] Every correction is written immediately to `editorial/narration-corrections/<version>-<draft>.json`: original prompt, rejected structured plan, exact local failure, Gemini’s explanation, reusable instruction, revised plan, and final outcome. This is the durable model-to-model handoff; another model uses it with the saved frame manifest rather than an expired remote session.
- [x] The existing narration-review card now shows a plain-language “What Gemini learned before rendering” section for a corrected draft. It displays the failure, explanation, better instruction, and original prompt on demand through a narrow local API route; it does not expose the provider session ID or private reasoning.
- [x] The before-render repair loop is capped at two corrective planning turns per explicit user action. It does not add a generic agent framework, arbitrary tools, extra web searches, automatic publishing, or automatic full-resolution export.
- [x] Fixed a contradiction in the no-caption contract: `caption_mode: none` now permits an intentionally empty caption and is covered by a renderer/model test.
- [x] Automated validation: Python compilation and `pytest -q` passed: **71 passed**; the suite proves the active-session ID is used, the model’s lesson is saved, the corrected plan renders, and no-caption beats remain valid.
- [x] Live external validation completed on `clip-03-v1/narration-1`: a measured 2.4-second dead-air gate failure was sent back in the active session. Gemini saved the explanation (“Beat 4 ended early …”) and an improved upfront instruction, returned a replacement plan, and the corrected 40-second preview rendered successfully. The saved record is `editorial/narration-corrections/clip-03-v1-narration-1.json`.

Cost/control decision: Gemini Interactions server-side continuation reuses the original active context, so correction turns send only the local failure text and structured correction schema. A successful plan becomes a local handoff record for later critic/model choice; a different model is not expected to rely on a provider-session ID. This remains a bounded reasoning workflow with explicit goals/rules and deterministic gates—not a new generic agent framework.

## Deferred Screen-Crop Refinement — 2026-07-24

User feedback after reviewing the first two successful narration previews: the creative/narration/text treatment is strong, but the source is a narrow iPhone screen capture. The current safe blurred-fit presentation leaves side dead space and retains unrelated iPhone chrome at the top.

Agreed later treatment (not applied to the current three-draft consistency batch): scale the real screen capture outward until it fills the 9:16 frame, keep the bottom edge as the anchor, crop excess from the top to remove phone chrome, and shift upward only enough to remove any remaining top gap/balance the composition. Never crop bottom content, stretch pixels, invent edges, use generated imagery, or vary the view arbitrarily within a video. First implement and visually compare this as one named local framing treatment against the current preserved previews; do not silently overwrite any existing draft.

## Three-Clip Consistency Batch — 2026-07-24

User decision: keep the successful creative treatment fixed and send each distinct Gemini-selected workflow from the six-minute source through it one by one. The audience/brand brief, `gemini-3.6-flash` creative director, `Kore` clear/confident voice, 17–19-word beat contract, caption choreography, local gates, and render treatment remained constant; only the source screen sequence changed.

- [x] `clip-01-v2/narration-6` — catalog-ingestion workflow; direct valid plan; 40-second 540×960 H.264/AAC review draft.
- [x] `clip-02-v1/narration-1` — pricing/research workflow; direct valid plan; 40-second 540×960 H.264/AAC review draft.
- [x] `clip-03-v1/narration-1` — catalog-export workflow; one real active-session pacing correction, then a valid 40-second 540×960 H.264/AAC review draft.

All three remain local review drafts only. None overwrote the source, parent clips, or each other; none was quality-loop rewritten, full-resolution exported, or published. The user’s initial visual assessment of the first two drafts was B+ or better. The crop/chrome treatment above is deliberately deferred so this successful batch stays comparable.

No-drift recheck:

- [x] The implementation uses the existing one-process FastAPI app, vanilla page, Pydantic/file ledger, FFmpeg, faster-whisper, and `google-genai` dependencies only.
- [x] No source video is re-uploaded for the new editorial planner/critic; no generated image, music, voice clone, B-roll, arbitrary editor tool, MCP, social credential, posting, or automatic final export was added.
- [x] The image loop remains a narrow review-draft quality mechanism. Initial long-source clip discovery is unchanged because it is the only stage where sequential video understanding is required.

## Phase Summary

| Phase | Status | Started | Completed | Context Recheck |
|---|---|---|---|---|
| 0. Governing Documents | Complete | 2026-07-23 | 2026-07-23 | Complete |
| 1. Local Foundation and Video Intake | Complete | 2026-07-23 | 2026-07-23 | Complete after visual-only correction |
| 2. Local Transcription | Complete | 2026-07-23 | 2026-07-23 | Complete after visual-only correction |
| 3. AI Selection and Exact Boundaries | Complete — real visual-only validation | 2026-07-23 | 2026-07-23 | Complete after real selection run |
| 4. Framing, Captions, Audio, and Previews | Complete | 2026-07-23 | 2026-07-23 | Complete |
| 5. Review Interface and Approved Export | In progress — real review/export pending | 2026-07-23 | — | Pending Phase 6 user review |
| 6. Hardening and Real-Video Acceptance | In progress | 2026-07-23 | — | Required after user review/export |
| 7. Editorial Foundation and Durable Revision Ledger | Complete — narrow local-only exception | 2026-07-23 | 2026-07-23 | Complete |
| 8. Human Original-and-Candidate Review | Complete — local review workspace | 2026-07-23 | 2026-07-23 | Complete |
| 9. Bounded Gemini Revision and Versioned Preview | Complete — real clarification-only validation | 2026-07-23 | 2026-07-23 | Explicit user authorization and result recorded below |
| 10. Gemini Creative-Director Loop, Grounded Research, Natural Narration, and Bounded Local Composition | In progress — 10A and focused 10B1 complete/live-validated; broader 10B–10C not started | 2026-07-23 | — | 10A and 10B1 context rechecks/live evidence recorded below |
| 11. Approved Social Package and Manual Posting Drafts | Not started | — | — | Requires an approved Phase 10 version |
| 12. Editorial Acceptance, Autonomous-Mode Readiness, and Final No-Drift Audit | Not started | — | — | Requires Phase 11 |

Allowed status values: `Not started`, `In progress`, `Implementation complete — external validation pending`, `Blocked`, `Complete`.

## Active Subtask

- Phase: DA-A — propagate the approved duration-agnostic contract.
- Subtask: Update dependent governing/public documents, run the cross-document contradiction and diff review, then record the exact DA-B build-entry state.
- Status: In progress — `GROUNDING-BASELINE.md` is now the first mandatory read; `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, README, and operator guides have been updated. Contradiction/diff checks remain.
- Scope requirement served: Remove governing ambiguity before changing the coupled selection, timebase, visual-window, Gemini TTS, caption, render, and timeout behavior.
- Evidence: owner-approved `GB-DA-001-v0.2`, `DAIP-001-v0.2`, and `DABC-001-v0.2`; documentation diff and scan results will be recorded at the DA-A exit gate.

Only one subtask may be marked active at a time.

## Focused Review-Flow Correction — 2026-07-23

User approval: “fix the UI/UX… logically figure out the flow” after reviewing complete desktop and phone screenshots of the existing page.

Old behavior: The page showed the new-upload form, every candidate, every decision, raw timing fields, export, and an editorial workspace together. `Export` looked like a final AI treatment even though it only produced a Phase 1 source excerpt. There was no clear user-controlled handoff to Phase 2.

New behavior: A resumed project hides the upload form and presents one Phase 1 candidate at a time. The user has a clear Keep/Skip/Decide Later choice, an optional collapsed timing adjustment, a count summary, and one forward action: `Continue to Phase 2`. That local action seeds only kept clips in the local ledger. Phase 2 then presents one chosen clip and saves explicit requests for timing, source-supported on-screen text, existing-audio cleanup, or free-text direction. It does not call Gemini, upload video, or render merely by entering or saving this screen.

Reason: The actual user could not tell what any button did, could not see what was running, could not distinguish export from an edited social version, and had no intelligible path to state the desired Phase 2 edit.

Documents updated: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and `PROGRESS.md`.

Files changed:

- `src/resono_clipper/static/index.html`, `styles.css`, and `app.js` — replaced the all-controls-at-once UI with the focused local review/handoff/request flow.
- `src/resono_clipper/app.py` — local-only `POST /api/projects/{id}/phase-two` handoff; it accepts only kept candidates and initializes local editorial records.
- `tests/test_api.py` — verifies that the handoff rejects an empty selection and seeds a kept candidate's local Phase 2 record.

Evidence:

- `./.venv/bin/python -m compileall -q src tests`, `node --check src/resono_clipper/static/app.js`, and `./.venv/bin/pytest -q` — 54 passed; the only warning is the existing FastAPI/Starlette test-client deprecation warning.
- Local browser captures reviewed at 1440px and 390px widths. They show one candidate and a single `Continue to Phase 2` action instead of the prior long multi-candidate control pile.
- The server was restarted only while idle. The source and existing `clip-01.mp4` export were not changed by this correction.

### Focused Flow Context Recheck

- [x] Reread `SCOPE.md` and confirmed the correction implements the required human flow without adding a timeline, dashboard, account, framework, or external service.
- [x] Reread the affected Phase 5, 7, and 8 requirements in `BUILD_PLAN.md` and retained the separate Phase 9 provider/render gate.
- [x] Reread `TECHNICAL_SPEC.md` and `EDITORIAL_PHASE_TWO.md`; the new local handoff is navigation/persistence only, not an AI edit.
- [x] Confirmed Phase 1 export is now clearly labelled as a current-source export, not an AI-improved social video.
- [x] Confirmed no Gemini call, media upload, FFmpeg revision render, generated voice/music, B-roll, or automatic publication was added.

## Phase 0 Completion Record

Completed deliverables:

- `AGENTS.md`
- `README.md`
- `SCOPE.md`
- `BUILD_PLAN.md`
- `TECHNICAL_SPEC.md`
- `ACCEPTANCE.md`
- `PROGRESS.md`
- `DOCUMENT_REVIEW.md`

Evidence:

- Scope and non-goals are explicit.
- Architecture, routes, state contracts, pipeline stages, UI, dependencies, failures, and tests are specified.
- Every implementation phase contains concrete subtasks and exit checks.
- Every phase contains a mandatory return to scope, prior phases, and prior completion evidence.
- The document-only audit is recorded in `DOCUMENT_REVIEW.md`.

### Phase 0 Context Recheck

- [x] Reread `SCOPE.md`
- [x] Reread Phase 0 in `BUILD_PLAN.md`
- [x] Compared all documents against the goal and non-goals
- [x] Confirmed that no application code was created
- [x] Confirmed no scope drift

Result: The documents describe a single-user local clip-generation tool and do not authorize SaaS infrastructure, automatic publishing, MCP, a full editor, or speculative features.

## Phase 1 Entry Record

Started: 2026-07-23

Authorization: The user explicitly authorized implementation after requesting a review of the planning documents.

Required context read before work:

- [x] `AGENTS.md`
- [x] `SCOPE.md`
- [x] `BUILD_PLAN.md`, including Phases 0–1
- [x] `TECHNICAL_SPEC.md`
- [x] `ACCEPTANCE.md`
- [x] `PROGRESS.md`, including the Phase 0 completion record

Scope check: The active subtask is explicitly required by Phase 1, uses only dependencies named in `TECHNICAL_SPEC.md`, and adds no out-of-scope feature.

## Planning Clarification Review — 2026-07-23

Finding: The original documents described the AI pipeline in detail but did not make its planned-versus-current status prominent enough. That made Phase 1 look like the product rather than the prerequisite.

Correction made:

- `AGENTS.md`, `README.md`, `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `ACCEPTANCE.md` now state that AI ingestion and candidate selection are mandatory core work.
- The documents now explicitly prohibit fixed timestamps, hard-coded clip choices, and extending intake after Phase 1 exit checks.
- The candidate contract now permits `framing_mode: null` after Phase 3; Phase 4 assigns the final framing mode. This corrects a staging defect without changing product scope.

Scope impact: None. The product goal is unchanged; this is a clarification and sequencing correction.

Phase 1 completed subtasks so far:

- [x] Create the Python 3.11 project and pinned direct requirements
- [x] Create `run.sh` that creates/uses the local virtual environment and starts on `127.0.0.1:8765`
- [x] Create configuration loading and startup validation for FFmpeg/ffprobe
- [x] Create the Pydantic project-state models
- [x] Implement atomic JSON persistence
- [x] Recover interrupted active states as retryable failures on startup
- [x] Implement project ID and directory creation
- [x] Implement multipart video intake with upload-size enforcement
- [x] Implement SHA-256 hashing and ffprobe metadata parsing
- [x] Reject unreadable, out-of-range, or video-less files clearly; accept valid no-audio files as visual-only sources after the approved correction
- [x] Serve the one-page vanilla interface
- [x] Display selected filename, intake progress, and validation errors
- [x] Add unit/API tests for state, path safety, valid intake, and invalid intake

## Phase 1 Completion Record

Started: 2026-07-23
Completed: 2026-07-23
Status: Complete

Completed subtasks:

- [x] Create the Python 3.11 project and pinned direct requirements
- [x] Create `run.sh` that creates/uses the local virtual environment and starts on `127.0.0.1:8765`
- [x] Create configuration loading and startup validation for FFmpeg/ffprobe
- [x] Create the Pydantic project-state models
- [x] Implement atomic JSON persistence
- [x] Recover interrupted active states as retryable failures on startup
- [x] Implement project ID and directory creation
- [x] Implement multipart video intake with upload-size enforcement
- [x] Implement SHA-256 hashing and ffprobe metadata parsing
- [x] Reject unreadable, out-of-range, or video-less files clearly; accept valid no-audio files as visual-only sources after the approved correction
- [x] Serve the one-page vanilla interface
- [x] Display selected filename, intake progress, and validation errors
- [x] Add unit/API tests for state, path safety, valid intake, and invalid intake

Files changed:

- `requirements.txt`, `pytest.ini`, and `run.sh` — pinned local runtime, test configuration, and local startup
- `src/resono_clipper/config.py`, `models.py`, `projects.py`, `media.py`, and `app.py` — local project intake, validation, state, and HTTP routes
- `src/resono_clipper/static/index.html`, `app.js`, and `styles.css` — one simple local intake page
- `tests/` — state, path safety, media, and API coverage

Commands and evidence:

- `./.venv/bin/pytest` — 13 passed on 2026-07-23; one existing Starlette/httpx deprecation warning only.
- `./run.sh` — FastAPI started successfully at `127.0.0.1:8765`.
- Local synthetic 61-second MP4 intake — project `example-project-fixture` was created with validated duration, audio, dimensions, FPS, and `completed_stages: ["intake"]`.
- `sha256sum /tmp/resono-phase1-valid-20260723.mp4 work/example-project-fixture/source.mp4` — both values were `5f63a3ab71078527fd948d829e4b1f97a18dc0d2d7144cd05e97363158d19912`.
- Invalid file intake — HTTP 400 with the user-safe message `The selected file is not a readable video.`

Acceptance/exit checks:

- [x] Start command works from a clean local virtual-environment setup.
- [x] A supported fixture produces a valid `project.json`.
- [x] Invalid fixtures produce clear errors.
- [x] Original fixture hash is unchanged.
- [x] All Phase 1 tests pass.

Failures or limitations:

- The test suite reports one dependency deprecation warning from FastAPI/Starlette's current test client. No dependency was added or changed for this warning.
- Phase 1 intentionally contains no transcription, Gemini request, candidate selection, or rendering code. Those mandatory AI workflow stages begin in Phases 2–5.

Decisions:

- Keep the intake page limited to intake status and request capture. The AI decision flow must not be simulated or claimed before it exists.
- Do not extend Phase 1 after its exit checks; proceed directly to local transcription.

### Phase 1 Context Recheck

- [x] Reread `SCOPE.md`.
- [x] Reread Phases 0–1 in `BUILD_PLAN.md`.
- [x] Reread all prior completion/context notes in `PROGRESS.md`.
- [x] Compared the implemented local intake against the goal, in-scope list, non-goals, and simplicity constraints.
- [x] Confirmed only direct dependencies listed in `TECHNICAL_SPEC.md` were used.
- [x] Confirmed no scope drift: no database, queue, remote service, MCP, publishing, dashboard, framework frontend, or AI-selection substitute was added.

Result: Phase 1 provides only the required safe local prerequisite. It preserves source bytes and records a resumable project, while the required AI workflow remains explicitly planned for the next sequential phases.

## Phase 2 Entry Record

Started: 2026-07-23

Required context read before work:

- [x] `AGENTS.md`
- [x] `SCOPE.md`
- [x] `BUILD_PLAN.md`, including Phases 0–2
- [x] `TECHNICAL_SPEC.md`
- [x] `ACCEPTANCE.md`
- [x] `PROGRESS.md`, including Phase 0 and Phase 1 completion/context records

Scope check: The active subtask is explicitly required by Phase 2. It advances the mandatory local word-timestamp transcription stage and adds no interface, infrastructure, remote call, or feature outside the stated scope.

Phase 2 completed subtasks so far:

- [x] Extract temporary 16 kHz mono audio with FFmpeg
- [x] Wrap faster-whisper behind the defined test seam
- [x] Use CPU `int8`, `small.en`, VAD, and word timestamps
- [x] Validate monotonic word and segment times
- [x] Save `transcript.json` atomically
- [x] Update project stage and completed-stage state
- [x] Skip a valid completed transcription on retry
- [x] Remove temporary PCM only after success
- [x] Surface transcription failure and Retry in the UI
- [x] Add transcript validation and resume tests using a fake transcriber

Phase 2 implementation evidence:

- `src/resono_clipper/transcribe.py` — a direct local Stage 2 service, FFmpeg WAV extraction, lazy CPU/int8 faster-whisper adapter, validated `transcript.json`, and safe retry behavior.
- `src/resono_clipper/models.py` — strict segment/word transcript models and monotonic, source-bounded timeline validation.
- `src/resono_clipper/app.py` — one background thread guarded by the existing one-operation lock, plus `analyze` and transcription-only `retry` routes.
- `src/resono_clipper/static/` — a single local “Create local transcript” action, polling status, and a visible Retry state. It does not claim that Gemini selection exists yet.
- `tests/test_transcribe.py` — required faster-whisper options, valid persistence, skip-on-retry, invalid-time failure/temporary-audio behavior, and background API behavior with fake transcribers.
- `./.venv/bin/pytest` — 18 passed on 2026-07-23; one existing Starlette/httpx deprecation warning only.
- `ffmpeg … /tmp/resono-phase1-valid-20260723.mp4 … /tmp/resono-phase2-audio.wav` followed by `ffprobe` — real local extraction produced `pcm_s16le`, `16000` Hz, `1` channel. The precise temporary test file was removed after verification.
- `./run.sh` — server restarted successfully at `127.0.0.1:8765`; `curl /` confirmed the updated local transcript action is served.

## Phase 2 Completion Record

Started: 2026-07-23
Completed: 2026-07-23
Status: Complete

Completed subtasks:

- [x] Extract temporary 16 kHz mono audio with FFmpeg
- [x] Wrap faster-whisper behind the defined test seam
- [x] Use CPU `int8`, `small.en`, VAD, and word timestamps
- [x] Validate monotonic word and segment times
- [x] Save `transcript.json` atomically
- [x] Update project stage and completed-stage state
- [x] Skip a valid completed transcription on retry
- [x] Remove temporary PCM only after success
- [x] Surface transcription failure and Retry in the UI
- [x] Add transcript validation and resume tests using a fake transcriber

Files changed:

- `src/resono_clipper/models.py` — transcript document, segment, and word contracts
- `src/resono_clipper/transcribe.py` — local audio extraction, faster-whisper adapter, validation, persistence, and resume service
- `src/resono_clipper/app.py` — one guarded transcription background operation and Retry route
- `src/resono_clipper/static/index.html`, `app.js`, and `styles.css` — minimal local transcription status/action
- `tests/test_transcribe.py` — Stage 2 unit and API coverage

Commands and evidence:

- `./.venv/bin/pytest` — 18 passed; one existing Starlette/httpx deprecation warning only.
- `./.venv/bin/python -m compileall -q src` — completed without errors.
- Real local FFmpeg/ffprobe extraction of the 61-second fixture — confirmed 16 kHz, one-channel `pcm_s16le` audio; temporary test WAV was removed afterward.
- `./run.sh` and `curl` — latest local application serves at `127.0.0.1:8765` with the transcription action.

Acceptance/exit checks:

- [x] A controlled fixture produces validated word timestamps through the service and persisted `transcript.json`.
- [x] A valid completed transcription is reused without rerunning the fake transcriber.
- [x] Invalid timestamps fail safely and retain temporary audio for Retry; success removes it only after persisted state is valid.
- [x] All Phase 1–2 tests pass.

Failures or limitations:

- No real user video or model download was run in Phase 2. The faster-whisper model loads only after the user starts local transcription; real-video acceptance remains Phase 6.
- The application correctly stops after local transcription. Gemini content selection is not yet implemented or claimed; that is the next mandatory phase.

Decisions:

- Use a standard PCM WAV container for the required 16 kHz mono PCM data so faster-whisper can read it directly.
- Keep the local model lazy-loaded to avoid downloading it merely when the local app starts or a video is selected.

### Phase 2 Context Recheck

- [x] Reread `SCOPE.md`.
- [x] Reread Phases 0–2 in `BUILD_PLAN.md`.
- [x] Reread all prior completion/context records and current Phase 2 evidence in `PROGRESS.md`.
- [x] Compared the implementation against the mandatory AI workflow, in-scope list, non-goals, and fixed simplicity constraints.
- [x] Confirmed no new dependency was added; faster-whisper and FFmpeg were already approved direct dependencies.
- [x] Searched the implemented code for databases, queues, frontend frameworks, hosting, publishing, analytics, MCP, B-roll, accounts, and WebSockets; none were added.
- [x] Confirmed no scope drift: this is local word-timestamp transcription only, not a fixed clip selector or an AI clip-generation claim.

Result: Phase 2 completes the first actual AI-processing input: validated local speech words on the video timeline. The next phase must use that real transcript together with the current video and user request for Gemini content decisions.

## Phase 3 Entry Record

Started: 2026-07-23

Required context read before work:

- [x] `AGENTS.md`
- [x] `SCOPE.md`
- [x] `BUILD_PLAN.md`, including Phases 0–3
- [x] `TECHNICAL_SPEC.md`, including Stage 3 and Stage 4 boundary requirements
- [x] `ACCEPTANCE.md`, including the mandatory AI workflow and selection coverage
- [x] `PROGRESS.md`, including Phase 0–2 completion/context records

Scope check: Phase 3 is the required first content-decision stage. Gemini must analyze the actual proxy, current transcript, and user request; local code is limited to structured validation and boundary safety, never a fixed candidate-selection substitute.

## User-Approved Phase 3 External-Test Deferral — 2026-07-23

User approval: “i will do that later. can we move on from that?”

Deferred test: One controlled real Gemini analysis after `GEMINI_API_KEY` is configured, including the source-proxy upload, structured response, and remote deletion behavior.

Reason: The user wants implementation of the deterministic rendering stages to continue before configuring the external credential.

Allowed continuation: Phase 4 may use fake-client candidates only for local framing, caption, audio, and renderer tests.

Not allowed: Claiming Gemini selection was verified; adding a hard-coded candidate selector; treating test fixture candidates as a production fallback; completing Phase 6 or requesting product acceptance.

Required later: The real Gemini test, followed by the complete real-source AI workflow acceptance chain, remains mandatory.

Phase 3 completed local implementation subtasks so far:

- [x] Validate `GEMINI_API_KEY` only when Generate is requested
- [x] Display the required Gemini upload notice
- [x] Define the Pydantic structured-response schema
- [x] Implement the exact selection prompt contract
- [x] Implement the Gemini client behind the defined test seam
- [x] Create the bounded 720p analysis proxy only after Generate
- [x] Upload only the analysis proxy
- [x] Wait for remote processing with a timeout
- [x] Delete the remote Gemini file in success and failure paths
- [x] Surface a warning when remote deletion cannot be confirmed
- [x] Persist validated `analysis.json`
- [x] Persist candidates with `framing_mode` unset until Phase 4 determines it
- [x] Reject malformed scores, times, and response fields
- [x] Implement word-boundary snapping and punctuation/silence preference
- [x] Enforce duration limits
- [x] Implement overlap deduplication
- [x] Compute overall scores locally
- [x] Allow fewer than three candidates with an explanation
- [x] Add tests for malformed responses, time clamping, boundary snapping, duration, deduplication, and local scoring

Phase 3 evidence so far:

- `src/resono_clipper/select.py` — actual Gemini Files/Interactions client, remote state polling, immediate two-attempt deletion, strict response validation, bounded H.264/AAC proxy, and deterministic local correction.
- `src/resono_clipper/models.py` — strict Gemini-only response schema; it forbids unrequested fields and never accepts an AI-supplied overall score.
- `src/resono_clipper/app.py` and `static/` — one `Generate Clip Suggestions` action only after local transcript completion, a clear Gemini upload notice, status polling, and selection Retry.
- `tests/test_selection.py` — fake Gemini Files/Interactions coverage for upload, active-state polling, strict schema, deletion after success and failure, deletion warning, proxy contract, local correction, duration enforcement, overlap deduplication, secret omission, and persisted candidates.
- `./.venv/bin/pytest` — 29 passed on 2026-07-23; one existing Starlette/httpx deprecation warning only.
- Real local proxy verification — FFmpeg produced an H.264/AAC proxy for the synthetic source; it remained 320×180 because the source was smaller than the 720p maximum. The exact temporary test proxy was removed afterward.
- `GEMINI_API_KEY` presence check — not set. No remote request, source upload, model charge, or fake selection claim was made.

## Phase 3 Conditional Completion Record

Started: 2026-07-23
Completed locally: 2026-07-23
Status: Implementation complete — external validation pending

The user-approved exception is the only reason Phase 4 may proceed. The local Gemini client, structured response validation, proxy-only upload contract, remote-file cleanup path, prompt, and boundary correction all have deterministic tests. The required one real Gemini test has not run because `GEMINI_API_KEY` is not configured. This record does not claim that a source was selected by Gemini in practice.

### Phase 3 Context Recheck

- [x] Reread `SCOPE.md` and confirmed semantic clip selection remains Gemini’s job, not local fixed rules.
- [x] Reread Phases 0–3 and prior completion evidence.
- [x] Confirmed the handoff permits only fake candidates through the existing test seam for later deterministic-stage tests.
- [x] Confirmed the Gemini API key, remote upload, and final real-source acceptance remain mandatory before Version 1 can pass.

Result: Local implementation is ready for the deferred real integration test; it is not an accepted AI-selection workflow yet.

## Phase 4 Completion Record

Started: 2026-07-23
Implemented: 2026-07-23
Status: In progress — Context Recheck

Completed subtasks:

- [x] Detect scene boundaries within each candidate
- [x] Sample scene frames and detect faces
- [x] Implement the dominant-face confidence rule
- [x] Assign each persisted candidate its `tracked_crop` or `fit_blur` framing mode
- [x] Implement safe-zone tracked crop with smoothing and scene resets
- [x] Implement the blurred-background fit fallback
- [x] Implement ASS phrase grouping from word timestamps
- [x] Implement the single fixed caption style and active-word emphasis
- [x] Escape caption content safely
- [x] Build FFmpeg commands as argument arrays
- [x] Apply the specified audio normalization
- [x] Render 540×960 previews
- [x] Validate preview streams and dimensions with ffprobe
- [x] Record render arguments and errors safely
- [x] Add unit tests for framing choice, crop bounds, caption grouping, and FFmpeg argument construction
- [x] Add small fixture renders for tracked and fallback framing

Files changed:

- `src/resono_clipper/reframe.py` — candidate-local PySceneDetect cuts, four-fps local MediaPipe face sampling, the dominant-face rule, smoothed safe-zone tracking, and safe fallback planning.
- `src/resono_clipper/assets/blaze_face_short_range.tflite` — the small bundled local MediaPipe detector asset required by the installed Tasks API; SHA-256 `b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f`.
- `src/resono_clipper/captions.py` — verbatim ASS phrase grouping, escaping, safe margins, and yellow active-word events.
- `src/resono_clipper/render.py` — atomic FFmpeg/ffprobe preview renderer, loudness normalization, local JSONL render logs, and persisted preview orchestration.
- `src/resono_clipper/app.py` and `static/app.js` — one existing Generate flow now automatically continues from successful Gemini selection into the local preview work and supports a preview retry. No new page, service, account, or worker was added.
- `tests/test_preview.py` — dominant/multiple/uncertain face cases, crop reset/deadband tests, caption tests, FFmpeg-array tests, preview service/API tests, and actual short tracked/fallback FFmpeg renders.
- `TECHNICAL_SPEC.md` and `README.md` — updated to describe the implemented local asset and accurate current state.

Commands and evidence:

- `./.venv/bin/pytest -q` — 39 passed on 2026-07-23; one existing Starlette/httpx deprecation warning only.
- `./.venv/bin/python -m compileall -q src` — completed without errors.
- Actual local FFmpeg fixture renders — both `tracked_crop` and `fit_blur` produced playable H.264/AAC 540×960 MP4 files and were validated with ffprobe inside the test suite.
- Real local PySceneDetect check on `work/example-project-fixture/source.mp4` — candidate-local scene scan returned a safe scene interval.
- Real local MediaPipe initialization check with the bundled detector — initialized successfully; a no-face synthetic source selected the required `fit_blur` fallback.
- `sha256sum work/example-project-fixture/source.mp4` — still `5f63a3ab71078527fd948d829e4b1f97a18dc0d2d7144cd05e97363158d19912`; the original working source was never altered.

Acceptance/exit checks:

- [x] Local fixture candidates receive playable 540×960 previews.
- [x] Controlled single-person detections use crop tracking with safe-zone smoothing and a reset at the next scene.
- [x] Multiple, missing, unsafe, or discontinuous faces use `fit_blur`.
- [x] Captions are local, verbatim, escaped, bounded to two lines, and use the fixed safe-area style.
- [x] All Phase 1–4 tests pass.

Failures or limitations:

- The pending Phase 3 real Gemini call means fixture candidates are only proof of the deterministic local Stage 4 implementation. They do not prove a real source’s semantic selection.
- A real talking-head quality review remains part of the required real-source acceptance run; no user source has been processed in this phase.

Decisions:

- Bundle the 224 KB MediaPipe BlazeFace Short Range asset locally because the installed MediaPipe Tasks API requires an explicit model path. This adds no Python dependency, setting, runtime download, service, or remote frame upload.
- Use a single scene-aware FFmpeg filter graph and a short direct service rather than a video-editing timeline or separate worker system.

### Phase 4 Context Recheck

- [x] Reread `SCOPE.md` and confirmed the renderer performs only local framing, captions, original-audio normalization, previews, and safe fallback behavior required for one personal user.
- [x] Reread Phases 0–4 in `BUILD_PLAN.md` and the Phase 0–3 completion/context records in this file.
- [x] Reread the framing, caption, audio, failure, and acceptance requirements in `TECHNICAL_SPEC.md` and `ACCEPTANCE.md`.
- [x] Compared every new file against the in-scope list and explicit non-goals.
- [x] Confirmed the only added asset is the local MediaPipe detector required by the already-approved `mediapipe` package; no direct dependency, setting, service, database, queue, frontend framework, publishing path, or MCP capability was added.
- [x] Searched implementation/tests for database, queue, framework, remote hosting, publishing, analytics, MCP, B-roll, voiceover, account, billing, and WebSocket additions; none were found.
- [x] Confirmed source hash preservation after the local scene/face checks and fixture rendering tests.
- [x] Confirmed the real Gemini integration and real-source acceptance are still explicitly pending and are not represented as completed functionality.

Result: Phase 4 completes the deterministic local post-selection path without expanding product scope. Phase 5 may now add only the defined review controls and approved-only full-resolution export.

## Phase 5 Entry Record

Started: 2026-07-23

Required context read before work:

- [x] `AGENTS.md`
- [x] `SCOPE.md`
- [x] `BUILD_PLAN.md`, including Phases 0–5
- [x] `TECHNICAL_SPEC.md`, including the local HTTP/interface contracts and Stage 8
- [x] `ACCEPTANCE.md`, including rendering/review coverage and the mandatory AI workflow gate
- [x] `PROGRESS.md`, including the Phase 0–4 completion/context records and the Phase 3 external-test deferral

Scope check: Phase 5 is limited to the existing local page, persisted candidate decisions/boundaries, local media links, preview regeneration for only an adjusted candidate, and full-resolution rendering only for kept candidates. It does not authorize a timeline, publishing, accounts, or any other editor capability.

## Phase 5 Completion Record

Started: 2026-07-23
Implemented locally: 2026-07-23
Status: Implementation complete — external validation pending

Completed subtasks:

- [x] Display candidate preview cards and progress polling
- [x] Display reason, transcript, and score breakdown
- [x] Implement Pending, Keep, and Reject
- [x] Implement numeric boundary fields and ±1 second controls
- [x] Validate and snap adjusted boundaries
- [x] Regenerate only the adjusted candidate preview
- [x] Enable export only when at least one candidate is kept
- [x] Render only kept candidates at 1080×1920
- [x] Validate completed files before atomic rename
- [x] Avoid overwriting existing exports
- [x] Display local output links
- [x] Verify source SHA-256 after export
- [x] Add API/service behavior tests for review, adjustment, and kept-only export

Files changed:

- `src/resono_clipper/review.py` — direct persisted Pending/Keep/Reject updates plus nearest-word snapping, 20–60 second validation, exact-transcript refresh, and targeted preview invalidation.
- `src/resono_clipper/render.py` — approved-only 1080×1920 H.264/AAC renderer, atomic validation, deterministic filename suffixes, source-hash verification, and export retry state.
- `src/resono_clipper/app.py` — the defined candidate PATCH, kept-only render, retry, and allowlisted local media routes using the same one-operation lock.
- `src/resono_clipper/static/` — candidate cards, local preview playback, score/reason/transcript display, compact decisions/boundary controls, and local output links on the existing single page.
- `tests/test_preview.py` — word snapping/targeted invalidation and kept-only/non-overwriting export coverage.

Commands and evidence:

- `./.venv/bin/pytest -q` — 41 passed on 2026-07-23; one existing Starlette/httpx deprecation warning only.
- `./.venv/bin/python -m compileall -q src` — completed without errors.
- Actual local full-render check — FFmpeg generated and ffprobe confirmed H.264/AAC `1080×1920` output from the original source/audio path; temporary check files were removed.
- `./run.sh` restart followed by `curl http://127.0.0.1:8765/` — the active local page serves `Suggested clips` and `Render approved clips` at `127.0.0.1:8765`.

Acceptance/exit checks:

- [x] Fixture candidates expose local preview/reason/transcript/score/decision/boundary data through the application state and existing page controls.
- [x] A boundary adjustment snaps to local words and invalidates only that candidate’s preview artifact.
- [x] Only kept candidates render; an existing output path is preserved and a deterministic suffix is used.
- [x] Controlled output validation confirms 1080×1920 H.264/AAC media and source-hash checks protect the working source.
- [x] All Phase 1–5 local tests pass.

Failures or limitations:

- The complete browser primary-user-story run cannot be claimed until the pending real Gemini request produces actual source candidates. Fixture candidates validate only the deterministic local review/export path.
- No real six-minute user source has been supplied or processed. Phase 6 remains required and may not pass until the user performs the deferred credential-enabled run.

### Phase 5 Context Recheck

- [x] Reread `SCOPE.md` and confirmed the only new controls are the exact review/approval/export controls required by the primary user story.
- [x] Reread Phases 0–5 in `BUILD_PLAN.md` and all prior phase completion/context records in this file.
- [x] Reread `TECHNICAL_SPEC.md` and `ACCEPTANCE.md`, including approved-only export, media path safety, source hashing, and real AI workflow requirements.
- [x] Confirmed no dependency, database, queue, hosted service, account, publishing integration, timeline, extra caption style, B-roll, altered speech, or MCP feature was added.
- [x] Confirmed the allowed local media route resolves only exact candidate preview/output files below their project directories.
- [x] Confirmed the working-source hash is verified before and after export and no original/source mutation path was introduced.
- [x] Confirmed documentation now describes the actual local review/export behavior and still does not claim the deferred Gemini test or real acceptance run passed.

Result: The local Version 1 implementation is ready for its required real Gemini and real-source acceptance run. This result is not user acceptance or a claim that AI selection has been verified in practice.

## Phase 7 Completion Record

Started: 2026-07-23
Implemented: 2026-07-23
Completed: 2026-07-23
Status: Complete — narrow local-only exception

Authorization at the time of this record: the recorded user-approved sequencing exception initially permitted this local Phase 7 ledger only. It was subsequently applied to the separate Phase 8 local workspace; see the Phase 8 record below. No external Gemini/research request, media upload, FFmpeg editorial render, source/candidate alteration, or social package is included in Phase 7.

Completed subtasks:

- [x] Define strict Pydantic models for the editorial brief, timestamped note, revision version, evidence item, research record, and provider-usage fields.
- [x] Create the local `editorial/` layout and atomic JSON readers/writers for `brief.json`, `revisions.json`, and optional `research.json`.
- [x] Seed each selected Phase One candidate as an immutable editorial version with source hash, source boundaries, parent lineage, and preview reference.
- [x] Store notes and plans as sanitized structured data only; never store a Gemini file ID, API key, hidden reasoning, or arbitrary command text.
- [x] Implement source-time/candidate-time mapping and candidate-context selection without rendering or invoking Gemini.
- [x] Define a bounded-context-proxy calculation using the documented 5-second margin, 120-second maximum, and strict source-duration clamping.
- [x] Add unit tests for atomic persistence, version lineage, source-hash matching, mapping, path safety, and rejected malformed ledger data.

Files changed:

- `src/resono_clipper/models.py` — strict Phase 7 local editorial contracts, safe artifact paths, project editorial index, source-hash lineage validation, and planned editorial stage enum values.
- `src/resono_clipper/editorial.py` — direct local ledger service, atomic brief/ledger/research persistence, idempotent immutable v1 seeding, timestamp mapping, and bounded context selection. It has no FastAPI route, Gemini client, subprocess, FFmpeg call, or media upload.
- `tests/test_editorial.py` — local-only persistence, restart reconstruction, immutable seeding, mapping, 5-second/120-second context rules, malformed model/path rejection, source-hash mismatch, and optional research-record coverage.
- `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, and `PROGRESS.md` — the narrow user-approved sequencing exception recorded before code work began.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — completed without errors.
- `./.venv/bin/pytest -q` — 50 passed on 2026-07-23. One pre-existing FastAPI/Starlette test-client deprecation warning remains; no dependency change was made.
- `sha256sum work/example-project-b/source.mp4` — remains `<redacted-private-source-sha256>` after Phase 7; the real source was not modified.
- The restart-persistence test creates a separate local `ProjectStore`/ledger service after initialization and reads the identical validated ledger from disk.
- The code and tests make no Gemini request, no web request, no media upload, no FFmpeg/subprocess invocation, and no browser/API route request.

Acceptance/exit checks:

- [x] The same source plus a local ledger reconstructs a selected candidate’s version history after a new local store/service is created.
- [x] No remote media upload or Gemini call is present in the Phase 7 service or tests.
- [x] Phase One source, analysis, candidates, and preview artifacts are not changed by the ledger initializer; only new `editorial/` JSON and the permitted project editorial index are written.
- [x] All Phase 1–7 tests pass.

Failures or limitations:

- The current real project was deliberately not seeded because the user has not selected/kept a candidate through the current Phase 6 review. Tests use a local synthetic project with a completed preview reference.
- There is deliberately no Phase 7 UI, endpoint, editable note workflow, Gemini plan, proxy file, revision rendering, overlay/audio change, research call, or post draft. Those are later, still-gated phases.

Decisions:

- Store one `revisions.json` ledger per project containing separate candidate histories rather than one ledger file per candidate. This keeps state local/simple while preserving immutable lineage for each selected candidate.
- Add the project’s small editorial index only after ledger initialization. It points to known local paths and selected candidate IDs; detailed notes/versions remain in the separate ledger.
- Require a completed existing preview before seeding v1 so an editorial version always points to a reviewable parent artifact.

### Phase 7 Context Recheck

- [x] Reread `SCOPE.md` and confirmed the ledger is explicitly in scope as the durable memory for timestamped notes and later bounded revisions.
- [x] Reread Phases 0–7 in `BUILD_PLAN.md`, including the recorded sequencing exception and its prohibition on Phase 8–11 work.
- [x] Reread `EDITORIAL_PHASE_TWO.md` and corrected its durable-ledger example to the implemented single-ledger/multiple-candidate-history contract.
- [x] Reread all prior completion/context evidence in `PROGRESS.md` and confirmed this phase does not revise the real source, Gemini selection, preview generation, review controls, or export behavior.
- [x] Compared the new models/service/tests with the scope, privacy boundary, non-goals, and simplicity constraints.
- [x] Confirmed no dependency, database, queue, cloud storage, account, frontend framework, endpoint, UI control, Gemini client, web call, media upload, FFmpeg/subprocess call, MCP surface, music/voice/B-roll, publisher, or analytics feature was added.
- [x] Confirmed only the permitted local project index and atomic `editorial/` JSON records are written; source/candidate/analysis/preview files remain untouched.
- [x] Re-ran `./.venv/bin/python -m compileall -q src tests` and `./.venv/bin/pytest -q`: 50 tests passed with only the pre-existing test-client deprecation warning.

Result: Phase 7 delivers the durable, safe foundation for human feedback. The separately authorized Phase 8 local workspace was then implemented without starting an AI editorial loop. Phase 9 remains blocked until the user completes the current Phase 6 review/export gate and explicitly authorizes it.

## Phase 8 Completion Record

Started: 2026-07-23
Implemented: 2026-07-23
Completed: 2026-07-23
Status: Complete — local-only workspace; Gemini resolution deliberately gated

Authorization: The user-approved Phase 7 sequencing exception explicitly permits Phase 8 local work: one-page original/candidate review, local briefs and notes, durable JSON persistence, and automated tests. It prohibits a Gemini editorial/research request, media upload, FFmpeg revision render, source/candidate alteration, social package, publication, and Phase 9–11 implementation before the normal Phase 6 gate passes.

Completed subtasks:

- [x] Add project-level local editorial brief controls for the documented audience, goal, platforms, claims/terms, reference URLs, audio policy, and future research opt-in.
- [x] Add one compact original-and-candidate workspace to the existing local page with source time and candidate-relative/source time visible together.
- [x] Let the user pause either local player, choose that exact timestamp, create/edit/delete a note, and mark it ready locally.
- [x] Restrict notes to the documented intent list; validate `other` text, candidate/source alignment, source bounds, and candidate-version bounds before local persistence.
- [x] Persist briefs and notes atomically in the existing local ledger and load the same data after a new service/store instance.
- [x] Add a candidate selector that retains an unsaved local note draft while the user moves between candidates.
- [x] Display the explicit `Resolve issues with AI` boundary, deliberately disabled under the Phase 6/Phase 9 gate; saving notes cannot call a model, render media, or research the web.
- [x] Display the current immutable v1 revision summary without changing source media, Phase One candidates, or previews.
- [x] Lock the older numeric boundary controls for a candidate once its editorial history exists, preventing a Phase One adjustment from invalidating its immutable v1 record.
- [x] Add API/unit/static-page tests for source-media allowlisting, brief persistence, note create/update/delete, timestamp validation, atomic persistence, and local page controls.

Files changed:

- `src/resono_clipper/models.py` — validated create/update note inputs used only by the local API.
- `src/resono_clipper/editorial.py` — local note load/create/update/delete methods on the Phase 7 ledger; no provider or media invocation exists in these methods.
- `src/resono_clipper/app.py` — local-only brief/note API routes and an allowlisted original-source media route.
- `src/resono_clipper/review.py` — rejects an old numeric boundary edit for a candidate once its local editorial history begins.
- `src/resono_clipper/static/index.html`, `app.js`, and `styles.css` — one compact side-by-side review workspace, note/brief forms, candidate navigation, timestamp display, and local unsaved-draft retention.
- `tests/test_editorial.py`, `tests/test_api.py`, and `tests/test_preview.py` — persistence, validation, source-route, local API, and editorial-boundary-lock coverage.
- `README.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `DOCUMENT_REVIEW.md`, and this file — actual status and the deliberate Phase 9 gate.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — completed without errors.
- `node --check src/resono_clipper/static/app.js` — completed without errors.
- `./.venv/bin/pytest -q` — 54 passed on 2026-07-23. One pre-existing FastAPI/Starlette test-client deprecation warning remains; no dependency was added or changed.
- `sha256sum work/example-project-b/source.mp4` — remains `<redacted-private-source-sha256>`; Phase 8 did not modify the current real source.
- The local API test verifies the original source route, a default/saved brief, `null` pre-initialization notes, saved timestamped note, restart-readable ledger, note update, and note deletion. It has no Gemini/FFmpeg/web test seam invocation.
- The idle localhost server was restarted after the code refresh with its existing Gemini process environment preserved without recording the secret. A localhost smoke check served the project page, the updated JavaScript boundary guard, and the allowlisted original-source route.

Acceptance/exit checks:

- [x] The existing one-page local UI has an original player, candidate player, shared source-time mapping, exact note controls, and candidate navigation; no timeline editor was added.
- [x] Note and brief saving use only local JSON routes. The Phase 8 action paths do not invoke Gemini, upload media, render, or perform web research.
- [x] A new `EditorialLedgerService(ProjectStore(...))` reads back saved local note history without remote state.
- [x] Candidate source boundaries, source bytes, analysis, and preview artifacts are unchanged by all Phase 8 local actions.
- [x] All Phase 1–8 implementation tests pass.

Failures or limitations:

- The visible `Resolve issues with AI` control is intentionally disabled, even for ready notes. Clicking it cannot be enabled until the Phase 6 review/export gate passes and the user explicitly authorizes the Phase 9 Gemini-proxy and versioned-render workflow.
- The current real project has not been initialized with an editorial note because the user has not yet selected a candidate in the new UI. That is normal: the first local save will create `editorial/brief.json` and `editorial/revisions.json` for that project without changing its source or existing previews.
- No browser automation or real media playback was claimed. Static page controls, local API behavior, model validation, and source allowlisting are covered by automated checks; human review of the real previews remains the explicit Phase 6 task.

Decisions:

- Use the original source's existing local media route, safely allowlisted as `/media/<project_id>/source`, rather than copying or proxying the original for review playback.
- Keep one native `<video>` player for the original and one for the current candidate. The app maps candidate offset to source time by `candidate.start + candidatePlayer.currentTime`; it does not build a timeline editor.
- Lock a selected candidate's older numeric Phase One boundary control after its first editorial save. This prevents the preview/player from diverging from the immutable v1 ledger; timestamped notes are the only later boundary-request path.
- Keep unsaved drafts in browser memory per candidate only. Saved notes remain the durable JSON record; drafts intentionally disappear on a full page reload because no silent draft persistence was required.
- Keep user-selected reference URLs as local brief context only. The page does not fetch them and the research checkbox does not trigger research.

### Phase 8 Context Recheck

- [x] Reread `SCOPE.md` and confirmed this is the exact in-scope human review workflow, not a new editing product or social platform.
- [x] Reread Phases 0–8 in `BUILD_PLAN.md`, including the narrow Phase 7–8 exception and the prohibition on Phase 9–11 execution.
- [x] Reread `TECHNICAL_SPEC.md` and `EDITORIAL_PHASE_TWO.md`, including source/candidate time mapping, durable local memory, no remote memory, no synthetic audio/captions, local-only research opt-in, and one-page limits.
- [x] Reread all prior completion and context evidence in `PROGRESS.md`; the current real-source Phase 6 acceptance remains open and is not misrepresented as complete.
- [x] Compared the routes, models, static UI, tests, and documentation with the goal, non-goals, privacy boundary, and simplicity constraints.
- [x] Confirmed no dependency, database, queue, cloud storage, account, frontend framework, dashboard, project-history screen, timeline, drag-and-drop editor, MCP, publisher, analytics service, generated voice/music/B-roll, Gemini editorial client, web search, media upload, or FFmpeg/subprocess path was added for Phase 8.
- [x] Confirmed Phase 8 writes only permitted local brief/ledger JSON and project editorial metadata on first save; it does not alter the current source, analysis, candidate, or preview files.
- [x] Re-ran compile, JavaScript syntax, and full test checks: 54 tests passed with only the pre-existing test-client deprecation warning.

Result: The user can now review a generated candidate next to the original, pause at the exact moment, preserve precise local feedback, and return to it later without relying on Gemini conversation state. The next action is not another build phase: it is the user’s Phase 6 visual review, Keep/Reject decision, and one approved export. Phase 9 remains intentionally locked.

## Phase 9 Completion Record

Started: 2026-07-23
Completed: 2026-07-23
Status: Implementation complete — the first real request remains an explicit user-triggered upload

User authorization:

The user explicitly instructed the application to be completed rather than left at a local-only Phase 2 handoff. This authorizes the already-scoped Phase 9 Gemini-plan upload, local preview render, and human-approved final local export. It does not authorize Phase 10 research, social publishing, synthetic media, or any other non-goal.

Completed subtasks:

- [x] Add an exact pre-upload disclosure derived from the selected candidate's ready notes and bounded source context.
- [x] Build only a 720p H.264/AAC local proxy for the selected short or documented 5-second-margin source interval; retain it locally as a version artifact and never upload the full original by default.
- [x] Add a strict Gemini envelope that repeats the source hash, candidate/version IDs, and context bounds, plus the constrained editorial plan.
- [x] Require Gemini remote-file deletion after both success and failure; record only a deletion warning, never a remote identifier or secret.
- [x] Validate identity, context, 20–60 second contiguous range, evidence, visual-only caption rules, source-audio rules, audio choice, and one fixed evidence-supported overlay before local rendering.
- [x] Render a separate 540×960 revision preview with the existing safe framing pipeline, verbatim captions only when local speech words exist, one fixed overlay style, and existing-source audio only.
- [x] Keep the original candidate and every prior revision unchanged; append a new ledger version with its parent, safe paths, sanitized request summary, plan, evidence, and returned provider usage when available.
- [x] Add an explicit human approval action that locally renders the reviewed revision at 1080×1920 and exposes its finished file without another Gemini request.

Files changed:

- `src/resono_clipper/revise.py` — the bounded proxy, Gemini Files client, strict response validator, durable revision writer, local preview renderer orchestration, and human-approved final export.
- `src/resono_clipper/models.py` — source-bound Gemini response envelope and sanitized revision request summary field.
- `src/resono_clipper/captions.py` — the one fixed source-supported editorial-label style alongside verbatim captions.
- `src/resono_clipper/render.py` — fixed existing-audio cleanup/normalization and policy-aware preview/full export paths; no replacement audio is possible.
- `src/resono_clipper/app.py` — explicit disclosure, Generate improved preview, and approve-final-video routes protected by the one-operation lock.
- `src/resono_clipper/static/` — plain-language disclosure, Generate improved preview action, improved-version review, and human approval/download controls.
- `tests/test_revise.py`, `tests/test_api.py` — bounded context, plan rejection, remote cleanup, rendering lineage, approval export, and disclosure coverage.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -q` — 58 passed on 2026-07-23; only the pre-existing FastAPI/Starlette TestClient deprecation warning remains.
- The local server was restarted with the configured environment after confirming the real project was idle. A local smoke check served the new Phase 2 controls and confirmed a kept Phase One clip cannot be sent to Gemini until the user explicitly enters Phase 2 and saves an edit request.

Limitations and honest status:

- The real Phase 9 request did run after the explicit disclosure. Gemini created `clip-01-v2` as a clarification-only decision that retained the exact `168.0–208.0` source range and parent preview. A later request returned incomplete JSON; it created no new artifact. Neither outcome overwrote the source or clip preview.
- The current source is visual-only for speech purposes. It cannot have invented spoken captions. Phase 10A’s separately labelled, user-approved narration option is allowed; music and replacement audio remain prohibited.
- Phase 10B/10C and Phase 11 remain unimplemented and are not represented as completed.

### Phase 9 Context Recheck

- [x] Reread `SCOPE.md` and retained the required AI → validated local renderer workflow, user control, source preservation, and no-generated-media boundary.
- [x] Reread Phases 0–9 in `BUILD_PLAN.md`, including the explicit 2026-07-23 authorization and every Phase 9 exit requirement.
- [x] Reread `TECHNICAL_SPEC.md` and `EDITORIAL_PHASE_TWO.md`, including the 120-second maximum, exact remote deletion behavior, visual-only rules, local durable memory, and fixed-treatment limits.
- [x] Reread earlier completion/context records in this file; the Phase One source hash, candidates, and existing source export remain untouched.
- [x] Confirmed the implementation adds no database, queue, cloud storage, account, framework, MCP control path, desktop/FFmpeg tool access for Gemini, B-roll, synthetic voice/music, arbitrary effects, research request, publisher, analytics surface, or timeline editor.
- [x] Confirmed that Gemini returns only strict JSON; all proxy creation, validation, framing, captions, audio handling, preview rendering, and final rendering stay local.
- [x] Confirmed the new render paths write only versioned outputs and preserve prior previews and the original source.

Result: Phase 2 now has a real completion path. A user saves specific requests, sees exactly what short context would be uploaded, explicitly requests Gemini's editorial plan, reviews the separately rendered local version, and only then clicks to create the finished 1080×1920 local video.

## Phase 10A Implementation Record — 2026-07-23

Started: 2026-07-23
Completed: 2026-07-23
Status: Complete — real Gemini director/TTS/local-render validation passed

Completed subtasks:

- [x] Added one explicit local `Create AI voice draft` action, a bounded-upload disclosure, voice/delivery choices, optional current-research choice, exact-script display, audio preview, narrated-preview display, and a separate `Use this voice` approval action.
- [x] Added a high-thinking Gemini director request with strict narration JSON, optional Google Search grounding, immediate temporary-video deletion, bounded source context, and no shell/desktop/filesystem tool access.
- [x] Added local source-evidence, duration, wording, voice, and audio-fit validation before TTS/rendering.
- [x] Added Gemini natural TTS using only a small built-in voice allow-list. It writes 24 kHz mono WAV files locally and records returned provider usage only when supplied.
- [x] Added local FFmpeg narration mixing: narration only for no-audio sources, or a quiet source bed under narration when a track exists. No music or voice cloning path exists.
- [x] Added versioned narration artifacts and an explicit 1080×1920 final-export route that cannot overwrite the source or parent preview.
- [x] Added fake provider and renderer tests for valid structured director requests, optional research, remote-file deletion, TTS decoding/failure, source grounding, word budget, local WAV/artifact persistence, audio mixing, and approval-only final rendering.
- [x] Ran the real in-browser director/TTS flow after safely starting a parallel local test instance from the configured environment, then restarted the normal local server onto the tested build.

Files changed:

- `src/resono_clipper/narration.py` — bounded Gemini director/TTS clients, local validation, WAV persistence, narration preview, and approval export service.
- `src/resono_clipper/models.py`, `config.py`, `app.py`, and `render.py` — narration state/records, model configuration, routes, and safe local audio mixing.
- `src/resono_clipper/static/index.html`, `app.js`, and `styles.css` — plain-language narration review and approval controls.
- `tests/test_narration.py`, `tests/test_api.py`, and `tests/conftest.py` — deterministic narration/service/provider and local-route tests.
- `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, `README.md`, and this record — scope, non-goals, staged tasks, and acceptance criteria.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -q` — 64 passed; one pre-existing FastAPI/Starlette test-client deprecation warning.
- `POST /api/projects/example-project-b/candidates/clip-01/editorial/narration/disclosure` — correctly disclosed only `clip-01-v2`, `168.0–208.0` seconds (40 seconds), with user-enabled research.
- Real `Create AI voice draft` — completed successfully. The local ledger records `narration-1`: 38-word source-grounded script, built-in `Kore` voice, 17.92-second WAV, and separately versioned 40-second narrated preview. Gemini chose not to issue a Search query, so no research citation was invented or stored.
- `ffprobe` — narrated preview is 540×960 H.264 with AAC audio and exactly 40.0 seconds. `volumedetect` found a safe −3.2 dB maximum. Sampled start/middle frames retained the real catalog-review workflow.
- Real `Use this voice` approval — the local 1080×1920 H.264/AAC final completed at `outputs/example-project-b/clip-01-v2-narration-1.mp4`: exactly 40.0 seconds and 3,984,130 bytes. The approval did not call Gemini again.
- The default local server on `127.0.0.1:8765` was restarted onto the tested build. Its served page contains `Add a natural AI voice` and `Create AI voice draft`; the temporary parallel test server was then stopped.

Failures or limitations:

- The user reviewed and explicitly approved the first voice draft before the first narrated final was rendered. Future drafts retain the same approval requirement.
- Phase 10B agent/tool-loop, Phase 10C automatic draft mode, Phase 11 post-copy package, auto-publication, music, voice cloning, arbitrary effects, and unrestricted MCP control remain unimplemented.

### Phase 10A Context Recheck

- [x] Reread `SCOPE.md` completely, including the no-drift rule, personal/local boundary, explicit user approval for this expansion, review-before-final rule, and the prohibited unrestricted-agent/voice-cloning/music/publishing paths.
- [x] Reread Phases 0–10A in `BUILD_PLAN.md`, including the 10A task list and the separately gated 10B/10C work.
- [x] Reread `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and prior phase records in `PROGRESS.md`.
- [x] Confirmed Gemini receives the bounded proxy/brief/notes only, returns structured media direction only, and never receives a raw FFmpeg command, arbitrary filesystem path, shell, desktop, social account, or publication tool.
- [x] Confirmed the implementation adds no database, queue, account, frontend framework, cloud storage, generic MCP surface, background music, voice clone, B-roll, stock search, publishing, scheduling, analytics, or timeline editor.
- [x] Confirmed the local source, prior previews, candidate output, and Phase 9 history are never overwritten by the narration path.
- [x] Confirmed no scope drift: Phase 10A is a distinct optional reviewable voice draft; it is not falsely represented as automatic final editing or autonomous publishing.

Result: The planned natural-voice part is concretely implemented, live-validated, and available in the default local app as a bounded reviewable second editing layer. It is not represented as an automatic final edit or autonomous publishing.

## Phase Detail Template

Copy this section for each implementation phase.

```text
## Phase N Completion Record

Started:
Completed:
Status:

Completed subtasks:
- [ ] Exact subtask copied from BUILD_PLAN.md

Files changed:
- path — purpose

Commands and evidence:
- command
- concise result

Acceptance/exit checks:
- [ ] check

Failures or limitations:
- None, or exact details

Decisions:
- Decision and reason

### Phase N Context Recheck
- [ ] Reread SCOPE.md
- [ ] Reread Phases 0–N in BUILD_PLAN.md
- [ ] Reread all prior phase completion records in PROGRESS.md
- [ ] Compared implementation against in-scope and out-of-scope lists
- [ ] Confirmed no unapproved dependencies or features
- [ ] Confirmed no scope drift

Result:
```

## Decision Log

| Date | Decision | Reason | Scope impact |
|---|---|---|---|
| 2026-07-23 | Use a hybrid pipeline: local transcription/rendering and Gemini multimodal selection | Best quality-to-complexity balance for this computer and a six-minute video | In scope |
| 2026-07-23 | Use one FastAPI process and vanilla browser files | Meets the required local UI without frontend/backend complexity | In scope |
| 2026-07-23 | Use project JSON files, not a database | One local user and one active job do not need a database | Prevents drift |
| 2026-07-23 | Use tracked crop plus blurred-fit fallback only | Covers the reliable v1 cases without building a layout engine | Prevents drift |
| 2026-07-23 | Do not present a virality percentage | There is no performance-calibrated ranking model | In scope |
| 2026-07-23 | Upload a reduced analysis proxy and request immediate remote deletion | Limits upload size while retaining multimodal analysis and makes the privacy lifecycle explicit | In scope |
| 2026-07-23 | Make the mandatory AI workflow explicit and allow a candidate to exist before framing | Prevents Phase 1 from being mistaken for the product and fixes Phase 3 → Phase 4 state sequencing | Clarification; no scope change |
| 2026-07-23 | Use a local append-only revision ledger, not Gemini files/chat state, for Phase Two memory | Gemini File API uploads are temporary; local source hash + notes + version lineage make revisions reproducible days or weeks later | User-approved scope extension |
| 2026-07-23 | Keep Gemini as constrained editorial/research analyst and FFmpeg as local executor | Gemini returns validated JSON; it does not control commands, media files, desktop tools, or a new MCP surface | User-approved scope extension |
| 2026-07-23 | Treat current trend research as optional, dated, cited advice after approval | Current research may inform post drafts but cannot predict views or authorize publication | User-approved scope extension |
| 2026-07-23 | Clarify that the real six-minute file is an acceptance fixture, not a product limit | The product supports separate local projects for 1–30 minute sources; one active job is only a simplicity/reliability constraint | Clarification; no scope change |
| 2026-07-23 | Permit Phases 7–8 local foundation and review workspace before the current Phase 6 human export review | The user expressly authorized building; the exception is limited to local JSON persistence, source/candidate mapping, local UI/note persistence, and tests | User-approved sequencing exception; Phase 9–11 remain gated |
| 2026-07-23 | Authorize Phase 9 bounded Gemini planning and local revision/final rendering | The user rejected a local-only handoff and explicitly required the workflow to be completed | Authorizes only the already-scoped user-triggered Phase 9 flow; Phase 10–11 remain out of active work |

## Silent/No-Audio Correction Record — 2026-07-23

Started: 2026-07-23
Completed: 2026-07-23
Status: Complete — real Gemini visual selection and preview rendering succeeded

Implemented behavior:

- Valid video files with no audio track remain valid intake projects.
- No audio skips FFmpeg audio extraction and Whisper entirely.
- An audio track with no usable speech persists `transcript.json` with zero segments, rather than a failed project.
- The one project warning explains that visual-only selection has no spoken captions or word-boundary snapping.
- Gemini receives an explicit visual-only prompt and must use the uploaded source video to choose its timestamps; no fixed selector, transcript, or caption text is created locally.
- Review edits retain validated numeric source timestamps when there are no words.
- Captions remain an empty ASS file, and FFmpeg maps/normalizes audio only when the source has an audio track.

Files changed:

- `models.py`, `media.py`, `transcribe.py`, `select.py`, `review.py`, `render.py`, and the existing one-page `app.js`.
- `tests/test_media.py`, `tests/test_transcribe.py`, `tests/test_selection.py`, and `tests/test_preview.py`.

Evidence so far:

- `./.venv/bin/python -m compileall -q src` — passed.
- `./.venv/bin/pytest -q` — 44 passed; one pre-existing FastAPI/Starlette test-client deprecation warning.
- The actual project `example-project-b` (398.48 seconds, existing AAC track with no usable speech) was retried after the server restart. It completed local transcription with `status: ready`, an empty persisted transcript, and the visual-only warning; its source SHA-256 remains `<redacted-private-source-sha256>`.
- The same project completed the required real Gemini visual-selection stage and local preview processing. The exact returned candidates and preview status are recorded below. No user acceptance or final export is claimed here.

### Visual-Only Correction and Real Gemini Run Completion

Commands and test evidence:

- `./.venv/bin/python -m compileall -q src` — passed after the visual-only correction.
- `./.venv/bin/pytest -q` — 44 passed; one pre-existing FastAPI/Starlette test-client deprecation warning only.
- The local server was restarted with the already configured process environment. The key was not written to a file, log, or progress record.

Real-source evidence:

- Project: `example-project-b`
- Source: `private-source-video.mp4`
- Source metadata: 398.483787 seconds, 1206×2622, approximately 59.97 fps, AAC track with no usable local speech.
- Source SHA-256 before/after analysis: `<redacted-private-source-sha256>`.
- Persisted transcript result: valid visual-only state with zero speech segments/words and an explicit warning; no invented captions were created.
- Gemini model: `gemini-3.6-flash`.
- Candidate selection completed from the actual analysis proxy. The user observed provider usage of roughly 40,000 input tokens and 2,000 output tokens; this is user-observed information, not an application-generated estimate, and the current app did not persist exact provider usage metadata from that response.
- Validated visual candidate ranges: `168–208` seconds, `295–335` seconds, and `358–398` seconds. Their stored titles respectively describe AI item cataloging from one photo, AI pricing research/market valuation, and one-click catalog export for estate-sale listings.
- All three corresponding local previews completed at `work/example-project-b/previews/clip-01.mp4`, `clip-02.mp4`, and `clip-03.mp4` using the safe `fit_blur` framing mode.

Remaining acceptance work:

- User must review the boundaries/visible content, choose Keep or Reject, and export at least one kept candidate before Phases 5–6 can pass.
- The visual-only source is not eligible for spoken captions. Its existing AAC track remains source audio; no voice, music, or replacement audio was generated.

### Visual-Only Correction Context Recheck

- [x] Reread `SCOPE.md` and confirmed visual-only handling preserves the mandatory AI workflow rather than substituting a fixed timestamp path.
- [x] Reread Phases 0–5 and the existing completion records.
- [x] Confirmed the correction added no service, dependency, screen, database, queue, account, publishing feature, MCP surface, generated media, or synthetic transcript.
- [x] Confirmed the source was not changed and remote Gemini selection used the actual source-specific proxy.

Result: A silent/no-usable-speech recording now proceeds through genuine Gemini visual selection, local validated preview rendering, and user review without pretending it contains speech. Phase One acceptance is still awaiting the user’s keep/export decision.

## Scope Change Log

Date: 2026-07-23
User approval: “fix it” after clarifying that some source videos have no audio.
Old scope: Valid no-audio or no-usable-speech sources failed the transcription stage, despite the intended AI social-video workflow.
New scope: A source without an audio track, or with no usable local speech, is a valid visual-only input. It persists an empty transcript state and warning, lets Gemini analyze the actual video with an explicit visual-only instruction, validates Gemini source timestamps without fabricated word boundaries, generates no spoken captions, and omits audio output only when no source audio exists.
Reason: The user’s real screen recording has no usable speech and is a normal source for the requested personal tool.
Documents updated: `AGENTS.md`, `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `ACCEPTANCE.md`, and `PROGRESS.md`.
Plan impact: A narrow correction reopens only the affected intake/transcription/selection/review/rendering behavior and tests. It adds no screen, service, dependency, infrastructure, voiceover, music, synthetic content, or other feature.

## Phase Two Editorial Scope Change Record — 2026-07-23

User approval: The user asked for the second part of the tool to support original-and-candidate review, exact timestamped feedback such as “start a few seconds earlier” or “remove the second half,” saved notes, an explicit AI-resolution step, durable references for later reruns, AI social-edit analysis, and optional researched manual-post drafts. The user explicitly required documents/tasks first, no drift, no overbuilt frontend/backend, and a local simple web interface.

Old scope: Phase One ended with limited candidate Keep/Reject/numeric-boundary review and approved export. It did not define durable editorial notes/version history, bounded re-analysis from source context, source-supported overlays/audio cleanup, optional grounded trend research, or manual post-copy drafts.

New scope: After Phase Six real-source acceptance and explicit user approval, the same local one-page application may implement Phases 7–11: a small original/candidate review workspace; saved timestamped notes; a local revision ledger; smallest-context Gemini editorial plans; validated, contiguous revision previews; existing-audio cleanup; one fixed source-supported overlay treatment; and optional dated/cited post drafts for manual posting. The user remains in the loop at every edit and publishing decision.

Reason: The user wants a personal, practical workflow that can make genuinely usable social clips without video-editing skill, while retaining control and avoiding the cost/privacy/complexity of repeatedly uploading the original or building a commercial platform.

Documents updated: `AGENTS.md`, `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, `PROGRESS.md`, `README.md`, and `DOCUMENT_REVIEW.md`.

Plan impact: Adds planned Phases 7–11 only. It does not change the current Phase One output, add dependencies, require a database/queue/frontend framework/MCP, add platform login/publishing/analytics, build a timeline, or create generated B-roll/music/voice. The later recorded sequencing exception permits the local-only foundations of Phases 7–8 before Phase 6 passes; every Phase 9–11 action remains gated.

## Phase 7 Sequencing Exception — 2026-07-23

User approval: “ok continue. DO NOT DRIFT! I'LL ALLOW YOU TO BUILD IT”.

Normal gate: Phase 7 ordinarily waits for the current Phase 6 human preview review, Keep/Reject decision, and one approved full-resolution export.

Limited authorization: Begin only Phases 7–8 local work after the real Gemini selection and all preview renders are complete. Permitted work is strict model definitions, atomic local `editorial/` files, immutable version seeding, source/candidate time mapping, bounded-context calculation, the one-page local original/candidate review workspace, persisted notes/briefs, and automated tests.

Still prohibited until the normal Phase 6 gate passes: any Gemini editorial/research call, file upload, FFmpeg editorial render, source/candidate alteration, social package, publication, or Phase 9–11 implementation.

Reason: The user wants the general reusable tool built now while keeping the current real-video review independent and without allowing a broad implementation jump.

Documents updated: `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `README.md`, `DOCUMENT_REVIEW.md`, and `PROGRESS.md`.

Required format for a user-approved change:

```text
Date:
User approval:
Old scope:
New scope:
Reason:
Documents updated:
Plan impact:
```

## Visual Review Cost Safety Correction — 2026-07-24

Date: 2026-07-24

User approval: “change that button” and “make sure it doesnt trigger everything.”

Old scope: `Check visual quality` launched a screenshot critique that could automatically create a corrected narration draft and repeat through up to six image-review/correction attempts. The user could reasonably mistake that button for a simple check even though it could spend on multiple Gemini/TTS/render operations.

New scope: The renamed `Review this draft once` action extracts only the current draft’s representative local screenshots, makes exactly one Gemini visual-critique call, saves the grade/explanation/lesson, and stops. It cannot retry, create or alter a draft, call narration/TTS, render a preview, export, publish, or trigger any other action. A draft with a saved review cannot run this control again.

Reason: The user needs a predictable, understandable, cost-safe review action—not an automatic sequence hidden behind a casual button.

Documents updated: `SCOPE.md`, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and `PROGRESS.md`.

Files changed:

- `src/resono_clipper/quality.py` — removed the correction loop and its narration-service dependency; retained one image critique/persist/finish path only.
- `src/resono_clipper/app.py` — names the route action as one visual review.
- `src/resono_clipper/static/app.js` — renamed the button, hides it after a result exists, and truthfully states that it will not change the video.
- `tests/test_quality.py` — proves the review does exactly critique → persist → finish, with no narration service available.

Commands and evidence:

- `./.venv/bin/python -m compileall -q src tests` — passed.
- `node --check src/resono_clipper/static/app.js` — passed.
- `./.venv/bin/pytest -q` — **74 passed**; one existing FastAPI/Starlette test-client deprecation warning only.

### Visual Review Cost Safety Context Recheck

- [x] Reread `SCOPE.md`; confirmed this is a direct cost/control correction to an in-scope optional visual review.
- [x] Reread the relevant Phase 10B2 plan and technical contract; removed automatic correction rather than expanding the system.
- [x] Reread `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, and prior quality-loop records; source, prior drafts, and review history remain preserved.
- [x] Confirmed no dependency, service, screen, queue, provider, source mutation, generated media, publishing path, or broader UI change was added.
- [x] Confirmed no scope drift: the only changed user-facing control is the visual-review button and its underlying behavior.

Result: The visible button now matches its plain-language promise. One click produces one AI screenshot review and nothing else.

## Deferred Step 2 Layout Review — Not Started

User request — 2026-07-27: Review the Step 2 candidate-selection layout later because the current bottom placement of `Keep this clip`, `Skip this clip`, and `Decide later` does not make sense to the user.

Status: Deferred review task only. No HTML, CSS, JavaScript, API, decision behavior, candidate state, preview, or workflow change is authorized or implemented by this record.

Later review requirements:

- Inspect the complete Step 2 flow on desktop and phone using real candidate content.
- Identify why the current bottom control placement makes the decision sequence unclear.
- Review the relationship between playback, Gemini's explanation, Keep/Skip/Decide Later, Previous/Next, the selected-count summary, and `Continue with N kept clips`.
- Propose the smallest layout correction that makes the next decision obvious while preserving the existing focused one-candidate-at-a-time flow.
- Preserve all current behavior: local-only decision persistence, Pending/Keep/Reject states, optional timing adjustment, candidate navigation, and the explicit Phase 2 handoff.
- Do not implement a timeline, dashboard, bulk controls, automatic AI action, render side effect, new dependency, or other feature during that future correction.
- Obtain user review of the proposed layout before implementation.

## Blockers

None.

## Deferred Ideas — Do Not Implement

This list is not scope:

- Social publishing
- Analytics feedback
- Active-speaker diarization
- Additional caption styles
- B-roll
- MCP control
- Local-only multimodal model

Moving an item from this list requires the Scope Change Control procedure in `SCOPE.md`.
