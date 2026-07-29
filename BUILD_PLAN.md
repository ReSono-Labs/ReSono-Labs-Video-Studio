# Build Plan

Build phases are sequential. Do not begin a phase until the previous phase’s exit criteria and Context Recheck are recorded in `PROGRESS.md`.

Every checkbox below is a subtask. Checkboxes are updated in `PROGRESS.md`, not silently completed.

## Core Workflow Sequence

The build is not complete after Phase 1. Phase 1 only makes a source safe to process. The AI-driven product is built by this mandatory sequence:

```text
Phase 1: validated local source
Phase 2: local word-timestamp transcript
Phase 3: Gemini video-specific candidate selection and boundary correction
Phase 4: scene-aware framing, captions, audio, previews
Phase 5: review decisions and approved export
Phase 6: hardening and real-source acceptance
Phase 7: local editorial foundation and durable revision ledger
Phase 8: human original-and-candidate review with saved timestamped notes
Phase 9: bounded Gemini revision planning and versioned preview rendering
Phase 10: Gemini creative-director loop, grounded research, natural narration, and bounded local composition
Phase 11: approved distribution package and manual channel drafts
Phase 12: editorial acceptance, autonomous-mode readiness audit, and no-drift audit
```

Do not expand Phase 1 once its exit checks pass. Do not substitute a generic transcript splitter, a fixed timestamp list, or a hard-coded clip rule for Phases 2 and 3.

### Approved Silent/No-Audio Correction

With the user's explicit approval on 2026-07-23, a valid source with no audio track or no usable local speech is a visual-only input, not a transcription failure. The same one-page application must skip Whisper, tell Gemini that selection is visual-only, use Gemini’s source-specific timestamps without inventing a word transcript, render no spoken captions, and omit audio processing/output when no source audio exists. This correction adds no UI, service, dependency, music, voiceover, or synthetic content.

### Deferred External-Test Exception

With explicit user approval recorded in `PROGRESS.md`, implementation may continue from Phase 3 to Phase 4 when all local Phase 3 behavior and fake-client checks pass but the one real Gemini test is deferred for lack of a credential or deliberate postponement.

This exception is narrow: it does not mark Phase 3 fully complete, does not permit a claim that Gemini selection was verified, and does not permit fixture candidates to become a production fallback. The real Gemini test and full real-source acceptance remain mandatory before Phase 6 can pass.

### Approved Failed-Draft Review Correction

With the user's explicit approval on 2026-07-28, a narration plan that exhausts its automatic local-gate corrections remains resolvable from `Review & export`. The clip-specific action follows the existing reviewed-draft revision pattern: retain the failed plan and exact failure, reconstruct the saved brief/direction and bounded source context, request a complete Gemini replacement, re-run deterministic and direct-video validation, and save only a passing new draft. It does not navigate back to setup, discard the failed record, bypass validation, add a second queue, or start parallel work.

That resolution must use the existing durable `active_operation` record to expose truthful milestones for Gemini work, validation, TTS generation, and local rendering. Browser polling reads those saved milestones; it must not infer progress from elapsed time or present all narration work as local rendering.

An approved finished output is already local. Its detail view uses one prominent `Open finished video folder` action backed by a narrow user-triggered endpoint that resolves only the current project's configured output directory. It does not expose arbitrary paths, replace approval, re-render, upload, publish, or add a file-management screen.

The project home may also expose one compact overflow menu per saved project for the user-approved `Rename` and `Delete project` actions. Rename stores only a separate display name. Delete requires explicit confirmation, is refused while local work is running, accepts no path, and removes only the validated project's work and output directories. These actions do not add search, filtering, bulk operations, a dashboard, another page, or a general file manager.

## Phase 0 — Governing Documents

Goal: establish sufficient instructions to build without relying on conversation history.

Subtasks:

- [x] Write the separate authoritative scope
- [x] Write mandatory anti-drift instructions
- [x] Define the minimal architecture and data contracts
- [x] Define ordered implementation phases and subtasks
- [x] Define progress tracking and context-recheck gates
- [x] Define acceptance tests and completion standards
- [x] Audit the complete document set

Exit criteria:

- A future model can identify the goal, non-goals, architecture, exact next task, tests, and phase protocol using only repository documents.
- No application code exists.

## Phase 1 — Local Foundation and Video Intake

Goal: start one local process, open one simple page, and safely create a project from a valid video.

Subtasks:

- [ ] Create the Python 3.11 project and pinned direct requirements
- [ ] Create `run.sh` that creates/uses the local virtual environment and starts on `127.0.0.1:8765`
- [ ] Create configuration loading and startup validation for FFmpeg/ffprobe
- [ ] Create the Pydantic project-state models
- [ ] Implement atomic JSON persistence
- [ ] Recover interrupted active states as retryable failures on startup
- [ ] Implement project ID and directory creation
- [ ] Implement multipart video intake with upload-size enforcement
- [ ] Implement SHA-256 hashing and ffprobe metadata parsing
- [ ] Reject unreadable, out-of-range, or video-less files clearly; retain valid no-audio videos as visual-only sources
- [ ] Serve the one-page vanilla interface
- [ ] Display selected filename, intake progress, and validation errors
- [ ] Add unit/API tests for state, path safety, valid intake, and invalid intake

Exit checks:

- Start command works from a clean environment.
- A supported fixture produces a valid `project.json`.
- Invalid fixtures produce clear errors.
- Original fixture hash is unchanged.
- All Phase 1 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–1
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

### User-Approved Source-Minimum Removal — 2026-07-27

The user explicitly removed the one-minute source-video minimum. Phase 1 intake must accept any readable supported video with a positive duration and retain the existing 30-minute maximum.

Subtasks:

- [x] Remove the 60-second lower bound from local media validation while still rejecting nonpositive duration and sources longer than 30 minutes.
- [x] Replace the `1–30 minute` intake message with truthful `up to 30 minutes` language.
- [x] Replace the former short-source rejection test with acceptance coverage for a valid source under one minute, plus explicit nonpositive and over-30-minute rejection coverage.
- [x] Update current public setup documentation without changing selection, editorial revision, narration, rendering, dependencies, or project artifacts.

Exit checks:

- A readable supported source under one minute creates a valid project.
- A nonpositive-duration source and a source over 30 minutes fail clearly.
- Existing intake and complete automated tests pass.
- The remaining 20–60-second excerpt and fixed four-beat narration contracts are reported honestly as a separate duration-agnosticity correction, not silently changed by this intake fix.

## Phase 2 — Local Transcription

Goal: produce a reliable local word-timestamp transcript when speech exists, or an explicit visual-only state when it does not, and resume safely.

Subtasks:

- [ ] Detect an absent audio track or unusable speech and persist the valid visual-only state
- [ ] Extract temporary 16 kHz mono audio with FFmpeg only when an audio track exists
- [ ] Wrap faster-whisper behind the defined test seam
- [ ] Use CPU `int8`, `small.en`, VAD, and word timestamps
- [ ] Validate monotonic word and segment times
- [ ] Save `transcript.json` atomically
- [ ] Update project stage and completed-stage state
- [ ] Skip a valid completed transcription on retry
- [ ] Remove temporary PCM only after success
- [ ] Surface transcription failure and Retry in the UI
- [ ] Add transcript validation and resume tests using a fake transcriber

Exit checks:

- A spoken fixture produces validated word timestamps; a no-audio/no-speech fixture completes as visual-only.
- Retry does not repeat a completed transcription.
- Temporary files and failure states behave as specified.
- All Phase 1–2 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–2
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

### Phase 2 Zero-Length Whisper Timestamp Correction — 2026-07-27

The user explicitly authorized fixing a real local transcription failure after Faster Whisper returned one nonblank word with `start == end` at the same instant as the following word began.

Subtasks:

- [x] Repair only an exact zero-length word when an adjacent valid word interval provides a deterministic boundary.
- [x] Preserve every word and strict monotonic ordering; continue rejecting missing, negative, reversed, blank, or irreparable timings.
- [x] Add adapter-level regression coverage for the observed zero-length case and for a genuinely invalid reversed timestamp.
- [x] Retry the retained real project transcription and verify the persisted word timeline.
- [x] Document the current fixed 20–60-second excerpt and four-beat/~40-second narration limitations plainly in the public README.
- [x] Run the complete validation and public-repository safety checks before the user-authorized commit and push.

## Phase 3 — AI Selection and Exact Boundaries

Goal: turn the video and transcript into a validated set of explainable, correctly bounded candidates.

This is the first phase that makes content decisions. Candidate timestamps must come from Gemini’s analysis of the current source video, current transcript, and current user request. Local code corrects the model’s boundaries; it does not replace the model with a fixed clip-selection recipe.

Subtasks:

- [ ] Validate `GEMINI_API_KEY` only when Generate is requested
- [ ] Display the required Gemini upload notice
- [ ] Define the Pydantic structured-response schema
- [ ] Implement the exact selection prompt contract
- [ ] Implement the Gemini client behind the defined test seam
- [ ] Create the bounded 720p analysis proxy only after Generate
- [ ] Upload only the analysis proxy
- [ ] Wait for remote processing with a timeout
- [ ] Delete the remote Gemini file in success and failure paths
- [ ] Surface a warning when remote deletion cannot be confirmed
- [ ] Persist validated `analysis.json`
- [ ] Persist candidates with `framing_mode` unset until Phase 4 determines it
- [ ] Reject malformed scores, times, and response fields
- [ ] Implement word-boundary snapping and punctuation/silence preference
- [ ] Enforce duration limits
- [ ] Implement overlap deduplication
- [ ] Compute overall scores locally
- [ ] Allow fewer than three candidates with an explanation
- [ ] Add tests for malformed responses, time clamping, boundary snapping, duration, deduplication, and local scoring

Exit checks:

- Fake Gemini responses deterministically produce the expected candidates.
- Invalid responses fail safely.
- No selected cut begins or ends inside a known word.
- The real API can analyze one test source with user approval.
- All Phase 1–3 tests pass.

Conditional implementation handoff:

- If the user explicitly defers only the real API test after all local Phase 3 checks pass, record `Implementation complete — external validation pending` in `PROGRESS.md` and proceed to Phase 4 using fake-client candidates solely for renderer tests.
- The real API check remains required before final acceptance; it is not waived.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–3
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 4 — Framing, Captions, Audio, and Previews

Goal: generate watchable low-resolution previews without unsafe crops or jitter.

Subtasks:

- [ ] Detect scene boundaries within each candidate
- [ ] Sample scene frames and detect faces
- [ ] Implement the dominant-face confidence rule
- [ ] Assign each persisted candidate its `tracked_crop` or `fit_blur` framing mode
- [ ] Implement safe-zone tracked crop with smoothing and scene resets
- [ ] Implement the blurred-background fit fallback
- [ ] Implement ASS phrase grouping from word timestamps
- [ ] Implement the single fixed caption style and active-word emphasis
- [ ] Escape caption content safely
- [ ] Build FFmpeg commands as argument arrays
- [ ] Apply the specified audio normalization
- [ ] Render 540×960 previews
- [ ] Validate preview streams and dimensions with ffprobe
- [ ] Record render arguments and errors safely
- [ ] Add unit tests for framing choice, crop bounds, caption grouping, and FFmpeg argument construction
- [ ] Add small fixture renders for tracked and fallback framing

Exit checks:

- Every candidate has a playable 540×960 preview.
- Single-person footage stays framed without obvious jitter.
- Unsafe or uncertain footage uses `fit_blur`.
- Captions remain inside safe bounds and follow the spoken words.
- All Phase 1–4 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–4
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 5 — Review Interface and Approved Export

Goal: let the user make the limited review decisions in scope and export approved clips.

Subtasks:

- [ ] Display candidate preview cards and progress polling
- [ ] Display reason, transcript, and score breakdown
- [ ] Implement Pending, Keep, and Reject
- [ ] Implement numeric boundary fields and ±1 second controls
- [ ] Validate and snap adjusted boundaries
- [ ] Regenerate only the adjusted candidate preview
- [ ] Enable export only when at least one candidate is kept
- [ ] Render only kept candidates at 1080×1920
- [ ] Validate completed files before atomic rename
- [ ] Avoid overwriting existing exports
- [ ] Display local output links
- [ ] Verify source SHA-256 after export
- [ ] Add API/UI behavior tests for review, adjustment, and kept-only export

Exit checks:

- The complete primary user story works through the browser.
- Rejected and pending clips are not fully rendered.
- Approved output dimensions, codecs, audio, and paths are correct.
- Source bytes remain unchanged.
- All Phase 1–5 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–5
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

### User-Approved Project Home and Focused Creative Workspace Correction — 2026-07-24

The user explicitly authorized a visual and workflow overhaul: use the established ReSono Browser Voice/Emergency visual language; begin with a choice between a new video and a saved local project; and make each chosen clip's creative direction understandable without technical controls. This is a narrow correction to the existing single-page UI and local persistence/API surface, not a new product architecture.

Subtasks:

- [ ] Inspect the shared ReSono visual language and carry forward its dark local shell, restrained blue/cyan gradient, surface hierarchy, status badges, and responsive behavior using only vanilla HTML/CSS/JavaScript.
- [ ] Add a small local project home with exactly two paths: `New video` and `Open project`; show saved projects as simple cards sorted by most-recent activity, with name, date, plain status, and one open action.
- [ ] Keep the existing one-page application: project home, review, and creative workspace are mutually exclusive local views. Do not add navigation, search, filters, bulk actions, accounts, a dashboard, or a second service.
- [ ] Rebuild Phase 1 as a clear visual clip list plus a focused candidate detail view. Preserve Keep/Skip and the explicit Phase 2 handoff; retain reasons, score detail, and raw timing behind disclosures.
- [ ] Rebuild Phase 2 as one chosen-clip creative workspace: candidate playback, optional original reference, audience, narration direction, on-screen-text direction, timestamped change notes, and one plain-language run action. Saving direction remains local; execution uses the already-scoped separate Gemini/local-render actions.
- [ ] Persist a per-candidate local creative-direction draft that supplies the existing bounded narration request and saved editorial note records. It must never trigger a provider call or render merely when saved.
- [ ] Show one truthful operation state (`Ready`, `Queued`, `Planning`, `Rendering`, `Needs attention`, or `Draft ready`) and preserve the existing one-operation lock. The user may navigate away or close the browser safely while the local task continues.
- [ ] Add API/unit/static behavior checks and manually inspect desktop and phone layouts. Do not alter candidate selection, Gemini prompts/contracts, TTS, quality gates, FFmpeg behavior, source files, or approval rules except to pass already-saved user direction into the existing request contract.

Exit checks:

- Opening `/` makes it obvious whether to create a new local project or reopen an existing one.
- A chosen clip can be understood, directed, and submitted for its already-scoped creative run without reading raw JSON or encountering a pile of competing controls.
- Existing project URLs, candidates, notes, drafts, approvals, and artifact paths still work unchanged.
- The single-page vanilla app remains responsive and no new dependency, worker, database, queue, hosted service, framework, project-management feature, or publishing path exists.

### User-Approved Compact Project Rename/Delete Correction — 2026-07-28

- [x] Add a backward-compatible optional project display name without changing the preserved source filename, working source path, source hash, or media bytes.
- [x] Add one compact secondary overflow menu to each saved-project row with `Rename` and `Delete project`; keep both actions off the focused Plan/Select/Create/Review work views.
- [x] Validate a nonblank bounded rename on the server and persist it atomically.
- [x] Require an explicit browser confirmation before deletion and reject stale/unconfirmed or active-operation deletion attempts.
- [x] Delete only the validated `work/<project_id>` and `outputs/<project_id>` directories; accept no caller path and preserve every other project.
- [x] Add store/API/static behavior tests for legacy display fallback, rename persistence, confirmation contract, active-work refusal, path isolation, and work/output removal.

Exit checks:

- A renamed project shows its new name after refresh/restart while its source metadata and bytes remain unchanged.
- A confirmed deletion removes only the selected project's state/media/artifacts and approved outputs, returns the browser to the refreshed project home, and cannot target another path.
- Project cards still have one primary `Open project` action and one unobtrusive management menu; no button pile, dashboard, bulk action, dependency, service, or unrelated workflow change exists.

## Phase 6 — Hardening and Real-Video Acceptance

Goal: verify reliability and quality on the user’s real six-minute source without adding features.

Subtasks:

- [ ] Run the full automated suite from a clean checkout/environment
- [ ] Run the failure tests in `ACCEPTANCE.md`
- [ ] Run one complete approved Gemini analysis on the real source
- [ ] Review every suggested boundary
- [ ] Review caption timing and safe placement
- [ ] Review crop stability at every scene change
- [ ] Confirm fallback framing protects multi-person or uncertain scenes
- [ ] Export at least one approved full-resolution clip
- [ ] Confirm source hash is unchanged
- [ ] Record runtime, model, commands, outputs, and findings
- [ ] Fix only failures against current acceptance criteria
- [ ] Repeat the complete acceptance run after fixes
- [ ] Complete the final no-drift audit

Exit checks:

- Every required acceptance case passes.
- At least one real output satisfies the publishable standard in `SCOPE.md`.
- No explicit non-goal has been implemented.
- Documentation matches the delivered behavior.

Mandatory final gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread every phase
- [ ] Reread all phase completion/context notes in `PROGRESS.md`
- [ ] Record the final no-drift Context Recheck
- [ ] Obtain user acceptance

## Phase 7 — Editorial Foundation and Durable Revision Ledger

Goal: prepare the smallest local, durable editorial record for the user-approved Phase Two workflow without adding a timeline, remote memory, or a second application.

Entry requirements:

- Phase 6 has passed its real-source acceptance gate and the user has explicitly approved entering editorial implementation.
- The implementation session has reread `EDITORIAL_PHASE_TWO.md` as well as the standard required documents.
- The active real project’s Phase One review/export record is preserved; this phase must not rewrite its original analysis or candidate history.

User-approved sequencing exception — 2026-07-23:

The user expressly authorized building the product before completing the current human review/export run. Because the real Gemini selection and all Phase One previews already exist, Phases 7–8 may begin now. This exception is limited to the local ledger foundation and human review workspace: it must not make a Gemini editorial/research call, upload media, render a revision, alter the source/candidates, or begin Phase 9 or later. The normal Phase 6 acceptance and explicit user decision remain mandatory before Phase 9–11.

Subtasks:

- [ ] Define strict Pydantic models for the editorial brief, timestamped note, revision version, evidence item, research record, and provider-usage fields.
- [ ] Create the local `editorial/` layout and atomic JSON readers/writers for `brief.json`, `revisions.json`, and optional `research.json`.
- [ ] Seed each selected Phase One candidate as an immutable editorial version with source hash, source boundaries, parent lineage, and preview reference.
- [ ] Store notes and plans as sanitized structured data only; never store a Gemini file ID, API key, hidden reasoning, or arbitrary command text.
- [ ] Implement source-time/candidate-time mapping and candidate-context selection without rendering or invoking Gemini.
- [ ] Define a bounded-context-proxy calculation using the documented 5-second margin, 120-second maximum, and strict source-duration clamping.
- [ ] Add unit tests for atomic persistence, version lineage, source-hash matching, mapping, path safety, and rejected malformed ledger data.

Exit checks:

- The same source plus the ledger can reconstruct a selected candidate and its revision lineage after a server restart.
- No remote media upload or Gemini call occurs in this phase.
- Prior Phase One analysis, source, and preview files remain unchanged.
- All Phase 1–7 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–7
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 8 — Human Original-and-Candidate Review

Goal: let the user review a candidate beside its original source, leave precise saved notes, and explicitly choose when AI may resolve them.

Subtasks:

- [ ] Add the project-level editorial brief controls specified in `EDITORIAL_PHASE_TWO.md`, with per-candidate override only where the document permits it.
- [ ] Add one compact original-and-candidate review workspace to the existing local page; display both candidate-relative and source timestamps.
- [ ] Let the user pause either local player and create, edit, delete, and mark-ready a timestamped note.
- [ ] Restrict note intents to the documented list; validate a short free-text explanation for `other` and preserve note source/candidate anchors.
- [ ] Persist notes immediately and reload them accurately after refresh or restart.
- [ ] Provide a candidate navigator that preserves unsent notes and allows the user to move to the next review.
- [ ] Require an explicit `Resolve issues` submission containing one or more ready notes; saving a note must never trigger a model call, rendering job, or web research.
- [ ] Show prior revision summary, evidence, and artifacts without altering the original or hiding older versions.
- [ ] Add API/UI tests for note timing, persistence, edit/delete, explicit-submit gating, restart recovery, and media-path allowlisting.

Exit checks:

- A user can reproduce the stated review flow on the existing one-page local UI without a timeline editor.
- Note saving and candidate navigation generate no external call and no media render.
- Original and candidate playback map to the same source timeline correctly.
- All Phase 1–8 tests pass.

Current implementation note — 2026-07-23:

The local brief, side-by-side players, timestamped-note persistence, candidate navigation, and revision summary are implemented under the recorded exception. The `Resolve issues` control remains deliberately unavailable even when ready notes exist: activating Gemini, uploading a proxy, or rendering a revision belongs to Phase 9 and remains blocked until the normal Phase 6 review/export gate passes and the user explicitly authorizes it.

### User-Approved Review-Flow Correction — 2026-07-23

The user rejected the existing all-controls-at-once page and explicitly authorized a focused UX correction. Before beginning any Phase 9 provider call, rebuild the local UI around this fixed order:

1. Phase 1 displays one candidate at a time with only Keep, Skip, playback, and an optional collapsed timing adjustment.
2. A visible selected-count summary supplies the only forward action: `Continue to Phase 2`.
3. Phase 2 is entered only through that action and shows one kept clip plus simple choices for timing, source-supported on-screen text, existing-audio treatment, and free-text feedback.
4. Saving feedback remains local. Any `Generate improved preview` action stays separately disclosed and user-triggered; it is the Phase 9 provider/render operation, not a page-navigation side effect.
5. Existing Phase 1 source exports are labelled `Export current clip` and never claimed to be an improved edit.

This correction permits the focused UI, local Phase 1→2 handoff, local request persistence, and tests now. It does not authorize an automatic provider call, generated music/voice, B-roll, a full timeline, a dashboard, or any other feature outside the current scope.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–8
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 9 — Bounded Gemini Revision and Versioned Preview

Goal: have Gemini analyze only the selected clip or minimal original context, return a constrained editorial decision, and produce a reviewable new version locally.

Authorization update — 2026-07-23:

The user explicitly directed the application to be completed rather than left at a local-only Phase 2 handoff. This authorizes Phase 9 implementation now. It authorizes only the documented, user-triggered Gemini editorial-plan upload and the corresponding local versioned preview render. It does not authorize Phase 10 research, social publishing, generated media, a timeline editor, or any other non-goal.

Subtasks:

- [x] Add a separate, user-triggered editorial upload notice describing whether the candidate proxy or bounded original-context proxy will be sent to Gemini.
- [x] Create only the calculated bounded proxy; never re-upload the full source by default.
- [x] Define and enforce the `approve_as_is`, `adjust_contiguous_range`, and `needs_user_clarification` structured Gemini response contract.
- [x] Send only the bounded proxy, relevant transcript words when available, current revision record, ready notes, and approved editorial brief.
- [x] Delete the remote Gemini file in success and failure paths and retain only local sanitized records.
- [x] Validate the plan’s hash, candidate, source range, contiguous 20–60 second duration, evidence ranges, caption policy, audio policy, and allowed overlay before rendering.
- [x] Reject synthetic voice, music, B-roll, arbitrary effects, publication, unsupported layout, invented spoken captions, or ungrounded overlay/post language.
- [x] Render a versioned 540×960 editorial preview through the existing local framing/caption/audio pipeline; never overwrite the parent version.
- [x] Preserve existing audio only according to the brief and apply cleanup/normalization only when source audio exists.
- [x] Present the new version for human approve, reject, or additional-note review; only the explicit approval action creates the final full-resolution file.
- [x] Add fake-client and validator tests for candidate-only context, boundary-expansion context, plan rejection, remote deletion, version lineage, silent-source rules, targeted re-rendering, and final-export approval.

Exit checks:

- A ready-note submission yields either a safe reviewable version, an honest clarification request, or a useful error; it never silently changes a candidate.
- The original and all prior revision artifacts remain available and byte-safe.
- A silent/visual-only source cannot receive a fabricated spoken caption or synthetic audio.
- All Phase 1–9 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–9
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 10 — Gemini Creative-Director Loop, Grounded Research, Natural Narration, and Bounded Local Composition

Goal: build the agentic editing loop that turns a user-approved source/brief into auditable, high-quality draft treatments. Gemini must reason about the actual clip and audience, use Google Search only when the user enables it, select from a small local treatment library, generate natural narration when requested, inspect the rendered result, and return a reviewable version. This is not autonomous publishing or arbitrary computer control.

Authorization update — 2026-07-23:

The user explicitly authorized the creative-director expansion and the natural-voice work: “build the loop. build the system” and “build the voice part now. not a crappy voice overlay, a natural sounding one too.” This permits the documented Phase 10 work below. It does not authorize unbounded local-agent permissions, voice cloning, generated music, social publishing, accounts, a full timeline, or automatic public release.

### Phase 10A — Natural narration draft (active first slice)

Subtasks:

- [x] Add an explicit local `Create AI voice draft` action for a selected editorial version; it states that the selected bounded clip/brief will be sent to Gemini and whether current Google Search research is enabled.
- [x] Use a high-reasoning Gemini director call to produce strict, source-grounded narration JSON: exact script, delivery direction, source evidence, and a concise rationale. The model may use Google Search only for user-enabled current audience/platform strategy, not unverified product facts.
- [x] Require the local validator to reject an invented claim, missing visual/transcript evidence, transcript impersonation, unsupported duration, or a script outside the permitted word/time budget.
- [x] Generate a local natural-speech draft using Gemini TTS with an allow-listed built-in voice and explicit delivery instruction. Store a 24 kHz WAV locally; never store a remote audio identifier or secret.
- [x] Mix the narration locally into a separately versioned 540×960 preview. When source audio exists, duck it beneath narration; when it does not, render narration alone. Never generate background music.
- [x] Show the exact script, voice/delivery choice, audio-only draft, narrated video draft, source evidence, research citations when used, and a plain-language `Use this voice` approval action.
- [x] Render 1080×1920 only after the user explicitly approves a narration draft. Earlier source/revision artifacts must remain byte-safe.
- [x] Add fake director/TTS tests for source grounding, no-audio mixing, word-budget rejection, artifact persistence, voice-draft approval, TTS failure, and no secret/remote-ID logging.
- [x] Run one real `Create AI voice draft` after the local server is safely restarted from the configured Gemini-key environment. Record the exact success/failure without exposing credentials.

Exit checks for 10A:

- [x] Local fake-provider tests prove a silent screen recording produces a natural-narrated draft only after a user action, with a visible exact script and a separate audio preview.
- [x] Local FFmpeg-command tests prove a source with usable audio preserves a quiet source bed beneath narration without fabricating a transcript.
- [x] A generated narration cannot become a final output without the separate `Use this voice` approval action.
- [x] All Phase 1–10A automated tests pass.
- [x] The live Gemini director/TTS call is validated through the restarted local app.

### Phase 10B — Agentic treatment loop and composition tool registry

Focused authorization update — 2026-07-23:

The user explicitly directed the build to skip to the visual/audio timing treatment: Gemini must visually inspect the clip, create audio that follows the actual screen sequence from start to finish, and produce clean timed text overlays. This authorizes the narrow Phase 10B1 slice below. It does not authorize an arbitrary effects system, raw tool access, music, voice cloning, publishing, or the remaining Phase 10B/10C work.

### Phase 10B1 — Timed narration and clean caption treatment (historical fixed-beat implementation; superseded for new drafts)

The checked and unchecked items in this subsection preserve the exact state of the earlier fixed-beat work. They are not active authorization. The 2026-07-28 duration-agnostic correction below owns all new narration implementation and acceptance work.

Subtasks:

- [x] Extend the strict director response with exactly four source-time narration beats of 9–11 seconds and 17–19 spoken words. Every beat names the visible interval, exact spoken line, optional clean caption phrase, emphasized term, safe caption placement, and Gemini-selected choreography: no text, phrase while spoken, word-by-word sequence, or phrase held through that beat’s audio.
- [ ] Enforce flow: the first beat starts within one second of the clip opening; the final beat reaches the final two seconds; no silence gap exceeds 1.25 seconds unless the director records a visible reason; each spoken/captioned claim is source-evidenced.
- [ ] Generate one built-in Gemini TTS audio segment per validated beat and compose those segments locally at their approved source times. Reject a segment that overflows its visual interval instead of drifting the audio over unrelated frames.
- [x] When a plan gate or measured TTS pacing gate rejects a plan, continue the same Gemini Interactions session with its exact local failure. Require a concise failure explanation, one reusable better upfront instruction, and a complete corrected plan. Save the complete local learning record; never save the remote interaction ID or private reasoning. Cap this before-render repair loop at two corrections per user-started draft.
- [x] When a corrected draft is rendered, show its saved learning record in the existing local review card: exact failure, Gemini’s concise explanation, reusable better instruction, and the original instruction on demand. No new dashboard or frontend framework is added.
- [ ] Render captions locally through one documented ASS treatment: a clean installed sans-serif font, high-contrast outline, two lines maximum, a restrained highlighted keyword, and no coverage of more than the chosen safe zone. The renderer must deterministically match Gemini’s declared phrase/audio timing and remove text when its chosen display interval ends.
- [ ] Preserve the original narration draft and final output; create a new versioned WAV, preview, caption track, and approval-only full-resolution export.
- [ ] Run fake-provider/media tests, then one user-authorized live Gemini clip run. Inspect the returned timing plan, audio/caption boundaries, and rendered preview before representing it as complete.

Exit checks for 10B1:

- [ ] The new narration begins at the visible opening, follows the full source sequence, and ends with the closing screen action.
- [ ] Every visible caption uses the Gemini-selected treatment, matches the narration currently playing, disappears at its declared audio-bound endpoint, and is readable without obscuring the primary UI.
- [ ] No unplanned dead air, unsupported claim, raw local tool call, music, cloned voice, or automatic publication path exists.
- [ ] The user can review the exact beats/script/audio/preview before any full-quality export.

### Phase 10B2 — Auditable single visual review and prompt lesson (implemented; live C-grade findings recorded)

Goal: give the user one evidence-based visual second opinion on a rendered draft. The system must inspect what was actually rendered, state why it failed, preserve the lesson for later prompts, and then stop without changing the draft.

Subtasks:

- [x] Before the first Gemini planning call, extract a compact local source-frame manifest from meaningful visual changes in the selected clip. Each record has a stable section key, source/candidate time, and safe local image path; it is not a generated image and does not require the full source video to leave the machine.
- [x] Change the first narration/treatment request to send that image manifest only, not the selected clip video. Require Gemini to return one frame-labelled treatment section for every logical visual part: section key, source time range, visible-action label, narration/caption intent, and safe placement.
- [x] Validate every returned section against the manifest’s source times/keys before TTS or rendering. Derive complete overlapping section coverage deterministically from the AI-selected source-time range while rejecting unknown section keys. Persist the frame-labelled plan locally so it is the durable context for a later correction rather than re-ingesting the original clip.
- [x] Add a typed `QualityReview` record containing rubric scores, one A–F grade, timestamped/frame-backed findings, a blocking/non-blocking flag, the precise reason each failure harms the social edit, the permitted correction, and `reusable_prompt_instruction` describing what Gemini should have been told before the first attempt.
- [x] Extract a representative screenshot set from the real 540×960 rendered preview using the persisted section keys/times (opening/hook, each caption or treatment change, important scene/UI change, middle, closing) and provide only those real images plus local timing facts to the Gemini critic. The critic receives the matching source-frame record/visible-action label for comparison. Never upload the full preview video for quality review and never generate or judge unrelated synthetic images.
- [x] Use the existing Gemini thinking request at `high` for the critic. Request an observable critique summary only; do not persist or display hidden reasoning/thought signatures.
- [x] Define the fixed quality rubric: visual-to-voice correspondence, full-clip audio flow, caption legibility/safe placement, source integrity, hook/structure, and restrained social polish. An A requires no critical finding and every rubric item at least 4/5; an A recommendation still requires the user’s approval before export.
- [x] Run exactly one Gemini screenshot critique for each explicit user action, save its grade/findings/lesson, and stop. It must not retry, regenerate, render, export, or create another draft.
- [x] Reject any proposed B-roll, generated image, music, cloned voice, unsupported claim, raw command, external-editor control, or export/publishing action.
- [x] Show one plain-language review card: grade, what failed, suggested next change, and reusable prompt lesson. It is an observation only; the user decides what to do next.
- [x] Add fake-critic tests for schema validation, evidence bounds, one-review-only behavior, failure/lesson persistence, and rejection of prohibited corrections. Then run one real Gemini critique on the rendered narration test draft and visually inspect its report against the actual frames.

Exit checks for 10B2:

- [ ] Every failed attempt explains the actual defect, why it matters, the exact correction, and a reusable upfront instruction; the record is readable weeks later without remote model memory.
- [ ] The first Gemini plan and every critique can identify the logical screen section by durable key, real source frame, source time, and visible-action label without re-uploading the source video.
- [ ] The critic sees the actual render and real extracted frames, not a generic description or fabricated testing image.
- [ ] A visual review makes exactly one critique call and cannot retry, regenerate, render, export, publish, access arbitrary local tools, or upload a full preview video for judging.
- [ ] The user can understand the grade and choose a version without reading raw JSON or technical logs.

Subtasks:

- [ ] Define one small, typed local tool registry: inspect bounded clip facts, read the durable project record, create a named treatment draft, render a named draft, inspect preview facts, and request an approved final export. No tool accepts a shell command, arbitrary filesystem path, social credential, or raw FFmpeg filter.
- [ ] Use Gemini 3 function calling with high thinking and, only when enabled, Google Search grounding. Preserve the provider interaction context/signatures only for the active job; persist a sanitized local decision log instead of remote state.
- [ ] Add a fixed maximum number of tool turns, timeouts, per-tool validation, user-safe errors, and an append-only local tool log.
- [ ] Create an initial named treatment library for this personal workflow: screen-demo proof, talking-head proof, and visual-process explainer. Each treatment has a documented allowed text, motion, crop, source-audio, and narration behavior. Gemini selects and parameterizes a treatment; it does not write arbitrary code or effects.
- [ ] Add a local visual-critique pass: Gemini sees the local low-resolution rendered draft and can either approve it or request one bounded corrective re-render. The correction must pass the same validators and create a new version.
- [ ] Research and test the isolated local Remotion composition worker as the preferred renderer for named animated-text treatments. It must not replace the vanilla browser UI, require a hosted service, or give the model source-code/shell access. Keep the existing FFmpeg renderer as the source-safe fallback.
- [ ] Add a local MCP adapter only after the direct embedded agent loop works. The adapter must expose the exact same narrow tool schemas to Gemini CLI; it must not be required by the browser application and must default to confirmation for render/final-export actions.
- [ ] Add tests for tool allow-list enforcement, turn limits, Google Search citation persistence, critique correction bounds, no arbitrary tool execution, and deterministic recovery after restart.

Exit checks for 10B:

- Gemini can complete one bounded treatment through the local registry and produce a reviewable draft without raw machine access.
- Research is only used when enabled and every displayed current-web claim has stored citations and date.
- The direct app workflow remains one local Python server plus an isolated renderer worker only when a named treatment needs it; no dashboard, account, queue, or cloud service is added.
- All Phase 1–10B tests pass.

### Phase 10C — Autonomous-mode readiness (not yet automatic publication)

Subtasks:

- [ ] Add a batch-safe `Create drafts automatically` mode that runs the already-tested agent loop for every kept candidate of one local project, one operation at a time.
- [ ] Keep final export and publishing approval separate until the user explicitly approves the autonomous finalization policy in a later scope revision.
- [ ] Record accept/reject/edit feedback on every treatment, script, voice, and final output so the agent has a local quality history for later runs.
- [ ] Define measurable autonomous-mode quality gates: source grounding, valid output, no prohibited claims, narration fit, readable text, no clipped audio, and a passed local critique.

Exit checks for 10C:

- One video can enter the system and receive fully automatic candidate and draft generation with no mid-run interaction.
- The system still stops at review/finalization until a separate scope update authorizes automatic final delivery or publication.

### Phase 10D — Adaptive planning and workflow simplification

This user-approved correction replaces the confusing direction/create loop without replacing the existing validated media backend.

- [x] Add one local `editorial/interview.json` containing the saved user/assistant transcript, current structured strategy brief, the project presentation mode, and timestamps. Do not persist provider interaction IDs or private reasoning.
- [x] Add a stateless Gemini interview route. Each call sends the saved local transcript and current curated guidance, asks at most one next question, accepts uncertainty, and may mark the current brief ready. Natural conversation is never rejected for malformed optional brief bookkeeping, and the user may continue to analysis at any time.
- [x] Tell the planning model exactly what this application does and that an already-uploaded source will be parsed next. Include only safe source context: display filename, duration, audio/speech state, current stage, saved goal, and candidate/draft counts.
- [x] Add user-controlled planning research. A supplied or explicitly requested public URL may use Gemini URL Context; explicit current-web research may use Google Search. Save dated citations/query metadata locally, show them in the plan, and never claim that research inspected the uploaded video.
- [x] Reconcile every successful natural planning reply with the current structured brief through a separate validated extraction fallback when the optional update is absent or malformed. Chat remains available even when extraction fails, and the UI shows what changed.
- [x] Default every project to `Assisted`. Let Gemini suggest `Advanced` when the user supplies precise production language, but require a user action to reveal or hide advanced controls.
- [x] Feed the saved strategy summary into Gemini clip selection and editorial narration planning.
- [x] Remove the fixed six-candidate product cap. Candidate count must follow source-supported quality and overlap rules, not a quota.
- [x] Make one `Analyze this video` action orchestrate the existing transcription, selection, boundaries, framing, and preview services sequentially. Persist each successful stage, skip valid completed work on retry, display exact milestones, and automatically open Step 2 when previews are ready.
- [x] Add one durable `active_operation` record and bounded heartbeat updates to project JSON. Polling must retry with bounded backoff after a transient connection failure, show the interruption, and resume without starting duplicate work.
- [x] Simplify Step 2 to one focused clip decision at a time: the primary Keep/Skip choice stays next to the current clip, Back/Next remain secondary navigation, optional timing stays collapsed, and one Continue action appears after at least one clip is kept.
- [x] Replace per-clip direction as the default with one auto-saved shared direction. Keep an explicit, optional per-clip override.
- [x] Replace `Save direction` plus `Create social draft` with one `Create drafts` action. It auto-saves the current direction and processes the chosen kept clips sequentially through the existing one-operation backend.
- [x] Persist the user-started draft queue locally with per-candidate states and failure isolation. A refresh, browser close, or transient polling failure must not lose queued work or silently repeat a completed draft.
- [x] Add a results overview that lists every kept clip with its own state: `Needs direction`, `Waiting`, `Creating`, `Draft ready`, `Failed`, `Approved`, or `Final ready`.
- [x] Resume a project at the earliest unfinished stage, or at results when any draft or final file exists. Never infer one clip's state from a project-wide completed-stage flag.
- [x] Move timestamped and visual-only correction controls behind `Request changes` on an existing result and keep voice/research/override controls hidden in Assisted mode.
- [x] Add bounded TTS controls: Assisted recommends an allow-listed built-in voice; Advanced may select an allow-listed voice and delivery direction. Preserve the current timed synchronization and prohibit cloning, uploaded voices, and automatic narration.
- [x] Reduce narration provider calls without changing the proven beat alignment: validate before TTS, make at most one initial TTS request per beat, use bounded local tempo/silence correction, cache accepted beat audio by exact text/voice/delivery, and stop before a visible per-draft request budget is exceeded.
- [x] Persist safe typed Gemini failures with operation, candidate, model, HTTP status, provider reason/quota category, and retry-after when supplied. Never save credentials, prompts, provider thought content, or raw request payloads.
- [x] Document every visible page, control, local file, upload boundary, and background transition in `README.md`.
- [x] Add deterministic fake-client/API/UI tests for interview persistence, URL/search consent and citations, uncertainty help, mode consent, strategy handoff, one-action analysis, heartbeat/reconnect, shared direction, durable sequential creation, voice allow-listing, TTS request budgets/cache reuse, safe provider failures, per-clip failure isolation, results navigation, and removal of the six-candidate cap.

Exit checks for 10D:

- A new project can save a planning conversation, analyze after the saved interview is marked ready, apply one direction to all kept clips, create drafts sequentially, leave, reopen, and land on a truthful results overview.
- A planning turn can inspect an explicitly supplied public URL and perform explicitly enabled current-web research with visible saved citations.
- One analysis action reaches reviewable suggestions without additional stage-start clicks, and a temporary poll failure does not stop truthful updates or create a duplicate job.
- “I don't know” produces useful outcome guidance and one next question rather than an error or a generic questionnaire.
- Advanced controls remain hidden by default and are revealed only by a user choice.
- Voice selection is simple in Assisted mode, bounded in Advanced mode, and never changes the no-cloning/no-automatic-narration boundary.
- A draft or failure on one candidate never changes the displayed state of another candidate.
- The existing Gemini validation, TTS, local FFmpeg render, human approval, and full-resolution export tests continue to pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–10
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

### User-Approved Planning Readiness and Zero-Result Recovery Correction — 2026-07-28

The user explicitly required both corrections after a real analysis started before the planning conversation was ready, returned zero moments, and left Step 2 blank.

- [ ] Disable `Analyze source video` until the persisted interview has `ready: true`; readiness must not require a fixed number of turns and “I don't know” remains valid.
- [ ] Enforce the same readiness rule at the server endpoint so a direct or stale-browser request cannot bypass the page.
- [ ] Keep a zero-candidate Gemini response valid and preserve its explanation, but render that explanation instead of an empty Step 2.
- [ ] Add deterministic API/static behavior coverage for premature rejection, ready-plan analysis, and zero-result presentation.
- [ ] Back up the affected ignored local project state and reset only its zero-result selection/preview completion, preserving source bytes, transcript, request, and completed interview.

Exit checks:

- Analysis cannot start before the saved interview is ready and starts normally afterward.
- A valid zero-candidate result is visible and understandable rather than blank.
- Resetting the affected project does not change its source hash or rerun/delete its completed transcription.
- No dependency, service, screen, provider, renderer behavior, or unrelated workflow changes.

### User-Approved Duration-Agnostic Gemini Correction — 2026-07-28

Authority: owner-approved `GROUNDING-BASELINE.md` candidate `GB-DA-001-v0.2`, implementation plan `DAIP-001-v0.2`, and build contract `DABC-001-v0.2`.

Goal: remove universal output-duration assumptions while preserving the existing 30-minute source maximum, Gemini-only synthetic voice, bounded provider work, deterministic local execution, source preservation, versioning, and human approval. Historical records above truthfully describe the old fixed 20–60-second/four-beat implementation; they do not control new drafts after this correction passes.

No later unrelated Phase 10 or deferred UI work may begin to make this correction appear complete. Complete these phases in order:

#### Phase DA-A — Propagate the approved contract (active)

- [x] Record owner approval of `OC-01` through `OC-05` and freeze the three `v0.2` planning documents.
- [x] Embed the complete Phase 03 build prompt in every duration-agnostic planning document.
- [x] Make `GROUNDING-BASELINE.md` the first mandatory project read in `AGENTS.md`.
- [x] Update `SCOPE.md` first with outcome-driven contiguous output duration, Gemini-only voice, explicit candidate-relative timing, semantic speech/silence intervals, and bounded scalable work units.
- [x] Update `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, README/docs, and `PROGRESS.md` so no active target contract requires 20–60 seconds, exactly four 9–11-second beats, a 1.25-second silence threshold, one eight-section manifest, or one 120-second whole-output context.
- [x] Run a cross-document contradiction scan and review the complete documentation diff against the approved grounding candidate.
- [x] Record the completed DA-A context recheck and exact DA-B build-entry state in `PROGRESS.md` and `DURATION-AGNOSTIC-BUILD-CONTRACT.md`.

Exit checks:

- The active governing/public target describes any positive contiguous output interval within the source.
- Fixed provider payload, retry, timeout, and window limits remain explicit safety controls but cannot cap final output duration.
- Gemini remains the only synthetic voice and no document promises provider-native generated-word timestamps.

#### Phase DA-B — Version timebase and persistence contracts

- [x] Add an explicit candidate-relative provider timebase and deterministic local source-time conversion.
- [x] Add backward-readable versioned manifest, narration, schedule, and failure records without rewriting prior artifacts.
- [x] Persist PCM duration, audible bounds, scheduled bounds, and alignment result. Explicit intentional-silence coverage remains a DA-E semantic-timeline field because the fixed-beat runtime has no truthful silence record yet.
- [x] Add nonzero-source-offset, missing/unknown-timebase rejection, legacy-read, and complete failure-evidence tests. Mixed per-segment timebases are structurally impossible because one strict plan-level timebase controls every returned segment.

Exit checks:

- No numeric-range heuristic infers whether provider time is absolute or relative.
- Existing saved projects remain readable and unchanged.

#### Phase DA-C — Remove final-output duration gates

- [x] Remove universal 20–60-second rules from Gemini selection, deterministic correction, manual review, and editorial revision.
- [x] Validate only finite ordered positive contiguous ranges contained in the source, plus evidence and complete speech/visual boundaries.
- [x] Window or compact long transcript evidence with deterministic source-time coverage.
- [x] Remove fixed-duration UI/error language and add short, 65-second, 130-second, and 1,800-second structural tests.

Exit checks:

- No active selection, review, or revision path contains a universal output-duration constant.
- Invalid, reversed, non-finite, out-of-source, or invented fallback candidates still fail.

#### Phase DA-D — Scale visual and editorial evidence

- [x] Build a complete local manifest whose section count follows meaningful changes and coverage needs rather than a global eight-section maximum.
- [x] Expose the manifest and long transcript/editorial context through bounded ordered windows with stable overlap and aggregation validation.
- [x] Treat the existing 120-second context limit as a per-window safety limit, never a whole-output rejection.
- [x] Add complete-coverage, missing/duplicate/reordered/hash-mismatch, restart-reconstruction, and fake-provider payload tests.

Exit checks:

- A greater-than-120-second fixture is covered completely across bounded requests.
- No request silently drops later sections or treats remote provider context as durable memory.

#### Phase DA-E — Replace fixed beats with semantic Gemini narration

- [x] Replace exactly four fixed narration beats with a variable ordered sequence of candidate-relative semantic speech and explicit intentional-silence intervals.
- [x] Generate every speech interval with the selected allow-listed Gemini voice in bounded semantic chunks.
- [x] Measure exact PCM duration and audible bounds before scheduling; reuse unchanged accepted PCM during a correction.
- [x] Use existing local Faster Whisper only to validate optional word-level alignment; use a truthful phrase-level measured fallback or reject word choreography when alignment fails.
- [x] Compose deterministic complete coverage locally and reject overlaps, uncovered intervals, out-of-evidence speech, empty PCM, or exceeded work-unit budget.

Exit checks:

- Short, approximately 65-second, and greater-than-120-second fixtures support variable segment counts.
- Intentional silence is valid only when explicit and visually justified; unplanned gaps fail regardless of length.
- Final composed audio duration equals candidate duration without stretching the source.

#### Phase DA-F — Scale framing, rendering, progress, and timeouts

- [x] Convert duration-correlated scene/face analysis and rendering into bounded observable work units while preserving the existing safe crop/fallback behavior.
- [x] Replace fixed whole-job failure deadlines with per-unit or work-scaled safety limits and durable heartbeat/progress.
- [x] Preserve the one-operation lock, atomic versioned artifacts, cancellation/retry safety, source hash verification, and human approval.
- [x] Add slow-unit, stalled-unit, long-healthy-job, resume, cancel, and output-integrity tests.

Exit checks:

- A healthy long job does not fail merely because it exceeds the old whole-operation deadline.
- A truly stalled work unit still terminates safely and records a retryable failure.

#### Phase DA-G — Integration and compatibility

- [x] Run the full deterministic suite, compile checks, JavaScript syntax check, and focused legacy-project compatibility tests.
- [x] Prove short, nonzero-offset, approximately 65-second, greater-than-120-second, maximum-source structural, alignment-failure, explicit-silence, and stalled-operation cases.
- [x] Verify source/prior-artifact hashes and a clean rollback comparison with commit `b627770`.

Exit checks:

- Every deterministic acceptance item in `ACCEPTANCE.md` passes.
- No dependency, provider, process, page, database, queue, publishing path, or unrelated feature was added.

#### Phase DA-H — Owner-authorized real acceptance

- [x] After deterministic gates pass, obtain authorization for the one real approximately 65-second Gemini director/TTS run.
- [x] Inspect the saved plan, bounded requests, measured audio, alignment result, explicit silence, captions, preview media facts, and source/artifact preservation.
- [ ] Require human review before any versioned full-resolution export.
- [x] Record the original blocking result, stateless-correction and measured-tail fixes, refreshed passing live evidence, remaining limitations, and rollback readiness in `PROGRESS.md`. Owner review remains pending.

Exit checks:

- The real approximately 65-second continuous case is not rejected at 60 seconds or coerced into four beats.
- The product is not called duration-agnostic until the real acceptance chain and all required deterministic checks pass.

### User-Approved Public Repository Preparation — 2026-07-27

Goal: prepare a safe, reproducible prospective first public commit without changing application behavior or publishing anything.

Subtasks:

- [ ] Audit all prospective tracked files and empty Git history for credential, token, private-key, personal-path, private-project identifier, and sensitive-media references.
- [ ] Keep `.env`, local work/output directories, source/generated media, virtual environments, caches, logs, editor/agent state, and operating-system metadata outside Git.
- [ ] Sanitize private development identifiers from public documentation while preserving accurate technical evidence and phase history.
- [ ] Make `README.md` sufficient for a new Linux user to understand prerequisites, configure a Gemini key, start the local app, run tests, understand provider/privacy boundaries, and distinguish implemented behavior from planned work.
- [ ] Add attribution for the bundled MediaPipe BlazeFace detector asset and verify that no unlicensed example media, screenshot, font, or other distributable asset is present.
- [ ] Run the complete automated checks and a clean-copy verification that excludes every ignored/private artifact and does not rely on the current `.venv`, `.env`, `work/`, or `outputs/`.
- [ ] Review the exact prospective first-commit file list and report unresolved publication decisions. Do not stage, commit, add a remote, push, create a GitHub repository, or change the user-selected PolyForm Noncommercial License 1.0.0 without the user.

Exit checks:

- The prospective public file set contains no detected credential, private key, local project data, source/rendered media, cache, virtual environment, or machine-specific absolute path.
- The repository is runnable from documented prerequisites and a credential-free `.env.example`; all automated tests pass in the clean-copy verification.
- Bundled third-party assets have a public attribution record.
- Documentation states the current implementation and known incomplete roadmap honestly.
- No runtime behavior, API, Gemini contract, TTS/render path, source/project artifact, dependency, service, or hosting mechanism changed.
- The selected PolyForm Noncommercial License 1.0.0 is included and accurately described; actual GitHub publication remains an explicit user action.

Mandatory correction gate:

- [ ] Record commands, findings, and exact prospective commit contents in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Recheck Phases 0–10D and this correction
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread prior completion/context evidence in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

### User-Approved Product Label Correction — 2026-07-27

Goal: identify the product consistently as `ReSono Labs Video Studio` and remove the incorrect assumption that every video is for social media.

Subtasks:

- [ ] Keep `ReSono Labs` as the company brand and use `Video Studio` as the product label in the browser, application metadata, and current public documentation.
- [x] Replace active social-video/short-video defaults in Gemini selection, interview, editorial, narration, and quality-review instructions with agnostic purpose-built video language.
- [ ] Preserve social video as one supported user-selected outcome rather than a default or product identity.
- [ ] Leave the existing `resono_clipper` Python package path and truthful historical progress records unchanged; a package migration is unrelated to this label correction.
- [ ] Run the full automated suite and current public-release scans without staging, committing, or publishing.

Exit checks:

- The browser and application metadata show `ReSono Labs Video Studio`.
- A blank project request asks Gemini for useful, self-contained moments without assuming a social destination.
- Active Gemini instructions do not treat social video as the universal use case.
- Current governing/public documentation uses agnostic product language; historical records remain truthful.
- No route, schema, renderer behavior, dependency, runtime artifact, package import, or approved source file changes.

### User-Approved Initial GitHub Publication — 2026-07-27

Goal: publish the exact audited noncommercial source repository to the user-supplied GitHub remote without uploading the Gemini key or any private runtime data.

Subtasks:

- [ ] Confirm `.env`, local work/output directories, virtual environments, caches, logs, source/generated media, and local tool/editor state remain ignored and absent from Git.
- [ ] Scan every prospective committed file for credential, token, private-key, private identifier, and machine-path patterns without printing `.env`.
- [ ] Re-run compilation, JavaScript syntax validation, automated tests, and local Markdown-link validation.
- [ ] Review and record the exact prospective first-commit file set.
- [ ] Create one initial commit, configure only `git@github.com:ReSono-Labs/ReSono-Labs-Video-Studio.git`, and push the reviewed branch.
- [ ] Verify the pushed branch/commit and confirm `.env` and private runtime data are absent from Git.

Exit checks:

- The pushed tree exactly matches the audited public set and contains no detected secret or private runtime artifact.
- `.env` remains ignored and untracked locally.
- The test and documentation checks pass before the commit.
- The configured remote exactly matches the user-supplied SSH URL.
- No CI, release, tag, hosted deployment, visibility change, or additional infrastructure is created.

## Phase 11 — Approved Distribution Package and Manual Channel Drafts

Goal: create a bounded, source-grounded distribution package for user-selected destinations only after the user approves an editorial version, without platform accounts, automated posting, or engagement promises.

Subtasks:

- [ ] Add the single fixed source-supported hook/CTA overlay treatment and any already-approved caption emphasis through the existing local renderer.
- [ ] Add the documented existing-audio cleanup and two-pass loudness-normalization path; keep it disabled for no-audio sources and never generate replacement sound.
- [ ] Permit a user-selected, separately disclosed Google Search-grounded research request only when the editorial brief enables it.
- [ ] Save returned research date, query metadata, source title, URL, and citation with the project; make no claim unsupported by a saved source or the original clip.
- [ ] Request strict post-draft JSON only for user-selected platforms after a user-approved editorial preview.
- [ ] Display editable/copyable channel drafts: title/hook, supporting copy, CTA, conservative hashtags when relevant, and optional source-supported thumbnail text.
- [ ] Record exact Gemini usage only when the API response provides it; do not estimate or manufacture token counts.
- [ ] Do not add platform credentials, posting, scheduling, analytics ingestion, a trend dashboard, or automatic recurring research.
- [ ] Add tests for approval gates, citation persistence, source-evidence requirements, research-off behavior, usage recording, no automatic publication, and silent-source audio/caption restrictions.

Exit checks:

- An approved revision can produce a reviewable final package with optional destination-appropriate drafts.
- Research is absent unless explicitly requested and saved citations are displayed with a date.
- The application does not promise views, virality, algorithm access, or successful posting.
- All Phase 1–10 tests pass.

Mandatory phase gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread Phases 0–10
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all prior completion/context notes in `PROGRESS.md`
- [ ] Record a no-drift Context Recheck

## Phase 12 — Editorial Acceptance, Autonomous-Mode Readiness Audit, and Final No-Drift Audit

Goal: prove the whole human-guided workflow works on a real approved candidate and remains a small local personal tool.

Subtasks:

- [ ] Run the full automated suite from a clean local environment.
- [ ] Perform the editorial acceptance run in `ACCEPTANCE.md` on a real candidate selected from the real source.
- [ ] Review original/candidate timestamp mapping, saved notes, candidate-context choice, revision decision, preview quality, audio/caption/overlay integrity, and final output.
- [ ] Restart the server and reconstruct the reviewed candidate from its local source and ledger without remote Gemini memory.
- [ ] If research was explicitly enabled, verify every displayed research claim/draft citation and date; otherwise verify no web research ran.
- [ ] Verify manual drafts can be copied without accounts, publishing, or analytics side effects.
- [ ] Record model identifiers, returned usage if any, exact artifacts, failures, and the user’s approval/rejection decisions without recording secrets.
- [ ] Fix only failures against the documented acceptance criteria and repeat the complete affected run.
- [ ] Complete the final full-document no-drift audit.

Exit checks:

- At least one real selected candidate has a human-approved, source-grounded editorial version or a documented honest decision not to revise it.
- The local ledger reproduces the decision context after restart and no remote state is required.
- No Phase Two non-goal has been implemented.
- Autonomous draft generation, if enabled, has passed its documented quality gates; it must not be represented as autonomous publishing.
- Documentation matches the delivered behavior and the user accepts the editorial workflow.

Mandatory final gate:

- [ ] Record evidence in `PROGRESS.md`
- [ ] Reread `SCOPE.md`
- [ ] Reread every phase
- [ ] Reread `EDITORIAL_PHASE_TWO.md`
- [ ] Reread all phase completion/context notes in `PROGRESS.md`
- [ ] Record the final no-drift Context Recheck
- [ ] Obtain user acceptance
