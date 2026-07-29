# Acceptance and Definition of Done

## Workflow Simplification Correction

- [ ] A new or saved project can open a locally persisted Gemini planning conversation before clip analysis.
- [ ] The interview asks one useful question at a time, treats “I don't know” as valid input, and offers outcome-appropriate recommendations without requiring a fixed number of turns.
- [ ] A natural interview reply succeeds even when its optional structured brief update is missing or invalid; the saved conversation still reaches downstream planning.
- [ ] Gemini is told that the source is already uploaded for later analysis and receives its safe filename/duration/audio/stage context; it never asks whether footage exists.
- [ ] An explicitly supplied public URL can be inspected with URL Context and explicitly enabled current-web planning can use Google Search; displayed findings retain dated local citations.
- [ ] The visible current plan is reconciled after each successful conversation turn or clearly states that the chat was saved without changing the plan.
- [ ] The local interview transcript and structured brief survive restart; no provider interaction/session ID is stored.
- [ ] `Analyze source video` is disabled until the persisted interview is ready, and a direct premature API request is rejected without starting an operation.
- [ ] Assisted mode is the default. Advanced controls remain hidden until the user enables them, including when Gemini recommends the switch.
- [ ] Assisted mode can use a recommended allow-listed built-in voice; Advanced can select only from that allow-list and bounded delivery guidance. No cloning or uploaded voice is accepted.
- [ ] Clip analysis receives the saved strategy and does not impose a six-candidate quota.
- [ ] One analysis action runs every unfinished analysis stage in order, persists completed work, shows exact progress, and opens clip review when previews are ready.
- [ ] A zero-candidate result displays Gemini's saved insufficient-material explanation and does not leave Step 2 blank.
- [ ] A transient browser polling failure is visible and recovers with bounded backoff without duplicate work.
- [ ] One shared direction can be used for every kept clip, while a user may choose an individual override for one clip.
- [ ] One `Create drafts` action auto-saves direction and runs kept clips sequentially under the one-operation lock.
- [ ] The draft queue and each clip's state survive browser refresh/restart in local JSON; browser memory is not the queue's source of truth.
- [ ] Every kept clip shows its own truthful state and next action. A draft on one clip never labels another clip `Draft ready`.
- [ ] Reopening a project with drafts lands on the results overview; clicking creation for an already completed clip is not the primary next action.
- [ ] A failed narration draft offers a clip-specific `Resolve with Gemini` action on `Review & export`, follows the same stay-in-review interaction pattern as `Make edits`, and never requires returning to draft setup.
- [ ] Failed-draft resolution sends the saved brief/direction, bounded source-video context, rejected complete plan, exact local failure/measurements, and unchanged constraints; it saves a new draft only after deterministic and direct-video validation.
- [ ] A resolution provider interruption preserves the failed plan and learning record and leaves the same review-screen action retryable without silently starting a fresh plan.
- [ ] During failed-draft resolution, the project header displays a refresh-safe durable milestone for Gemini resolution, replacement validation, narration generation, or local preview rendering; it does not call every stage `Rendering locally`.
- [ ] A completed visual or narrated export shows a large `Open finished video folder` button. It opens only the current project's fixed local output directory and accepts no caller-controlled path; it does not download, mutate, upload, publish, or re-render media.
- [ ] Each saved-project row has one compact secondary menu—not a field of management buttons—with rename and confirmed delete. Rename survives restart without changing source metadata/bytes. Delete is refused during active work and removes only the selected project's validated work/output directories.
- [ ] Precise timing/visual correction controls appear only after the user requests changes on a result.
- [ ] Normal timed narration makes one initial TTS call per validated semantic speech segment, reuses cached unchanged segment audio, and stops before exceeding the visible work-unit correction budget.
- [ ] A Gemini failure displays and persists only safe operation/model/status/quota/retry detail and never a key, prompt, payload, raw response, or provider reasoning.
- [ ] The README maps every visible control to its local state change, background work, upload boundary, and next destination.

Passing unit tests alone does not make the project complete. Version 1 is complete only when every required behavior below is demonstrated and recorded in `PROGRESS.md`.

## Duration-Agnostic Gemini Correction Gate

This gate is controlled by owner-approved `GB-DA-001-v0.2`, `DAIP-001-v0.2`, and `DABC-001-v0.2`.

- [ ] Candidate and editorial-revision validation accepts any finite positive contiguous interval contained in the source and applies no universal 20–60-second rule.
- [ ] New provider narration timing declares candidate-relative time and local conversion handles a nonzero source start exactly; no numeric-range heuristic guesses timebase.
- [ ] New narration uses a variable ordered set of source-evidenced semantic speech and explicit visually justified silence intervals, not exactly four beats.
- [ ] The combined timeline covers exactly `0..candidate_duration` with no overlap or uncovered interval. Intentional silence is valid when recorded and evidenced regardless of length; an unplanned gap fails regardless of length.
- [ ] Every Gemini speech segment records exact decoded PCM duration and audible bounds before scheduling. Failure records preserve the sanitized measured values.
- [ ] `word_sequence` captions require validated alignment of the exact generated Gemini audio. Alignment failure uses a truthful measured phrase-level treatment or rejects word choreography; it never fabricates evenly divided word timing.
- [ ] The complete local visual manifest and transcript/editorial evidence may scale beyond eight sections and 120 seconds through bounded ordered windows with continuity and aggregation validation.
- [ ] Provider/request size, retry, and timeout limits remain bounded per work unit or scale with known work; they do not truncate or reject an otherwise valid complete output.
- [ ] Existing saved projects and legacy narration/manifests remain readable without mutation.
- [ ] No new TTS provider, model, direct dependency, process, page, database, queue, publishing path, or arbitrary tool surface was added.
- [ ] Source files, prior candidates, drafts, and exports remain unchanged and versioned.

## Public Repository Release Gate

- [ ] No prospective tracked file contains a detected real API key, access token, private key, password, private source filename/hash, local project ID, cloud-project identifier, or machine-specific absolute path.
- [ ] `.env`, `work/`, `outputs/`, `.venv/`, caches, logs, local agent/editor state, and video/audio artifacts are ignored and absent from the prospective tracked file list.
- [ ] `.env.example` contains a placeholder only.
- [ ] `README.md` documents Linux/Python/FFmpeg prerequisites, local setup, test commands, Gemini cost/privacy boundaries, current limitations, and the implemented four-stage flow.
- [ ] The bundled MediaPipe detector is the only non-code binary and has a third-party attribution record.
- [ ] No private or unlicensed example media, screenshot, font, transcript, project JSON, or generated artifact is included.
- [ ] A clean copy excluding ignored files passes Python compilation, JavaScript syntax validation, and the complete automated test suite without reading the current `.env`, `.venv`, `work/`, or `outputs/`.
- [ ] The exact prospective first-commit file list is recorded and reviewed.
- [ ] Preparation completes with no file staged, committed, pushed, or connected to a remote; any later initial publication uses only the separately user-authorized, re-audited file set.
- [ ] `LICENSE` contains the user-selected standard PolyForm Noncommercial License 1.0.0, and public documentation accurately describes the project as source-available with commercial use restricted.
- [ ] The initial GitHub commit contains no `.env`, private runtime data, credential-shaped value, or machine-specific identifier; its remote and pushed commit match the user's supplied destination.

## Mandatory AI Workflow Gate

The product fails acceptance if it only ingests or mechanically splits a video. Before it can be called an AI-assisted video-production tool, one real source must complete this chain:

1. Local word-timestamp transcription when speech exists, or an explicit valid visual-only state when it does not
2. Gemini analysis of the source analysis copy, available transcript or visual-only notice, and user request
3. Structured, video-specific candidate moments with reasons and score dimensions
4. Local correction to real word/sentence boundaries when words exist, or validation of source-specific visual timestamps when they do not
5. Reviewable vertical previews made from those candidates

The acceptance record must show that candidate choices came from the actual source and request. Fixed timestamps, static fixture candidates, or a generic transcript splitter do not satisfy this gate.

Implementation may use fake Gemini candidates to build and test later deterministic stages only when a user-approved external-test deferral is recorded in `PROGRESS.md`. This does not satisfy this gate: before acceptance, the actual source, its real transcript, the user request, Gemini selection, local boundary correction, and rendered previews must complete as one chain.

## Product Definition of Done

- [ ] The application starts locally through `run.sh`.
- [ ] The server binds to `127.0.0.1` by default.
- [ ] One simple browser page supports the complete primary user story.
- [ ] The initial browser view makes `New video` and reopening one saved local project clear, without adding search, filters, bulk actions, a dashboard, or project-management features.
- [ ] A valid six-minute source can be ingested without changing the original.
- [ ] Clicking Generate clearly communicates the Gemini upload.
- [ ] Only the reduced analysis proxy is uploaded, and remote deletion is requested after success or failure.
- [ ] Local transcription produces validated word timestamps when speech exists, or a valid empty visual-only transcript state when it does not.
- [ ] Gemini returns structured candidates or an honest insufficient-material result.
- [ ] Final boundaries align with local word timings when available; visual-only candidates retain validated Gemini source timestamps.
- [ ] Every candidate has explainable score dimensions.
- [ ] Every candidate has a playable 540×960 preview.
- [ ] Unsafe tracking uses the blurred-fit fallback.
- [ ] Captions are readable and substantially synchronized when spoken words exist; silent outputs do not invent spoken captions.
- [ ] The user can Keep, Reject, and adjust boundaries.
- [ ] Phase 1 shows one candidate at a time; review, timing adjustment, source export, and Phase 2 controls are not presented as one competing control pile.
- [ ] Continuing to Phase 2 requires at least one kept candidate, creates only local editorial records, and does not upload media, invoke Gemini, or render a revision.
- [ ] Phase 2 lets the user save an explicit timing/on-screen-text/existing-audio/free-text request before any separate Generate Improved Preview action is available.
- [ ] Only kept candidates are rendered at 1080×1920.
- [ ] Approved outputs are valid H.264 MP4 files with AAC audio when the source has audio, and no invented audio otherwise.
- [ ] Source SHA-256 remains unchanged.
- [ ] Failures preserve completed work and expose Retry.
- [ ] Restarting the server can resume a known project.
- [ ] Automated tests pass.
- [ ] A real source produces at least one user-approved publishable clip.
- [ ] After Phase One acceptance and user approval to enter Phase Two, the same page can show the original and selected candidate/revision together with source-time mapping.
- [ ] Timestamped editorial notes persist locally, survive restart, and never trigger an AI call or render merely when saved.
- [ ] An explicit Resolve Issues request uploads only the candidate proxy or smallest documented source-context proxy, records a versioned local revision plan, and retains the original/source unchanged.
- [ ] Gemini’s editorial response is strictly validated before FFmpeg runs; an invalid, unsupported, ungrounded, or non-contiguous plan fails safely.
- [ ] A visual-only/no-audio source receives no fabricated spoken captions or replacement source audio during editorial revision. It may receive a separately approved, source-grounded Gemini narration draft with a displayed exact script and local WAV artifact.
- [ ] An approved editorial version can produce a source-supported overlay/audio treatment and optional destination-specific drafts; current research is cited and dated when explicitly requested.
- [ ] A user-triggered narration draft has source evidence, a valid narration-length budget, a natural TTS audio preview, and a separate narrated video preview. Its final export requires explicit approval.
- [ ] Gemini may use Google Search only when the user enabled current research; displayed current-web claims have a saved citation and date.
- [ ] The agent loop can call only its documented typed local tools. It cannot issue raw shell commands, browse arbitrary local files, control the desktop, or publish.
- [ ] No social login, scheduling, publication, platform analytics ingestion, unbounded MCP control surface, or view/virality guarantee exists.
- [ ] The final scope audit finds no implemented non-goal.

## Required Automated Coverage

### State and Safety

- Valid and invalid project JSON
- Atomic state replacement
- Generated IDs and safe project paths
- Path-traversal rejection
- Upload-size rejection
- Secret omission from JSON and logs
- Single-operation lock and HTTP 409 conflict
- Stale active state becomes retryable after server restart
- Safe project-home summaries include no source paths, hashes, secrets, raw prompts, transcripts, or cross-project analytics, and are sorted by last local activity
- Legacy projects without a display name fall back to the source filename; rename persists a bounded display name only
- Project deletion requires explicit confirmation, refuses active work, accepts no path, and preserves every non-target project while removing the target work/output directories

### Media Intake

- Valid supported fixture
- Unreadable file
- File with no video stream
- File with no audio stream completes as a valid visual-only project
- Valid positive-duration source shorter than one minute is accepted
- Nonpositive source duration is rejected
- Source longer than 30 minutes
- Source hash unchanged
- ffprobe timeout/failure

### Transcription

- Monotonic words accepted
- An exact zero-length Whisper word sharing the following valid word's start is repaired deterministically without dropping either word
- Out-of-order or out-of-bounds words rejected
- Completed transcript skipped on retry
- No-audio and no-usable-speech sources persist an empty visual-only transcript instead of failing
- Failure leaves source and completed stages intact

### Selection and Boundaries

- Valid structured AI response
- Missing and extra unsafe fields rejected
- Score outside 0–5 rejected
- Times outside duration clamped or rejected as specified
- Start and end snap to word boundaries when words exist; visual-only candidates retain validated source timestamps
- Punctuation and silence preference
- Positive finite source-contained candidate enforcement with deterministic 5-second, 19-second, approximately 65-second, 130-second, and full-source cases
- More-than-60% overlap deduplication
- Overall score computed locally
- Zero-candidate result with explanation
- Premature analysis rejected until the saved interview is ready; ready interview permits the unchanged analysis chain

### Framing and Captions

- Dominant-face case chooses tracked crop
- Multiple/no/uncertain face case chooses fit blur
- Crop stays inside source bounds
- Tracking resets at scene cut
- Safe-zone movement suppresses small jitter
- Caption phrase break at punctuation
- Caption phrase break at pause
- Caption length and two-line constraint
- ASS escaping for punctuation and brace-like input

### Rendering and Review

- FFmpeg is invoked without a shell
- Preview is 540×960
- Full output is 1080×1920
- Output contains H.264 video and AAC audio when source audio exists; no-audio sources render without an audio stream
- Rejected and pending candidates are not fully rendered
- Boundary edit invalidates only the affected preview
- Existing export is not overwritten
- Invalid partial export is not published as complete
- Source hash verified after export
- An explicit visual-review action makes one Gemini screenshot critique only; it cannot trigger a revision, TTS call, local render, export, or automatic retry.

### Editorial Ledger and Human Review (Phases 7–8)

- Editorial brief, notes, revision versions, research records, and provider-usage fields validate strictly and write atomically
- A ledger version references the current source hash, candidate, parent version, and safe local artifact paths
- Candidate-relative and original-source note times map correctly and reject out-of-range values
- Notes persist across restart, can be edited/deleted, and retain historical parent-version context
- Saving, editing, deleting, or navigating notes makes no Gemini call, render call, or web-research call
- Resolve Issues is unavailable without one or more explicitly ready notes
- Original and candidate players resolve only allowlisted local media paths
- Prior previews and version records remain available after a later revision

### Editorial Gemini Plan and Rendering (Phase 9)

- Interior notes choose candidate context; boundary-expansion notes choose the documented 5-second-margin clamped original context and divide context longer than 120 seconds into deterministic ordered windows
- Gemini upload disclosure identifies every exact bounded context window, and each remote file deletion path runs after success and failure
- Editorial response rejects missing/extra fields, wrong source hash/candidate/version, out-of-context bounds, non-contiguous cuts, and nonpositive/out-of-source duration
- Every altered boundary and overlay has valid source evidence
- Unsupported synthetic voice, music, B-roll, arbitrary effects, tool execution, publication, and command text are rejected before rendering
- Visual-only sources reject spoken caption requests; no-audio sources reject existing-audio cleanup or output audio mapping
- A revision preview is versioned and does not overwrite its parent; the original source hash remains unchanged
- `needs_user_clarification` records a useful state without rendering a speculative edit

### Distribution Package and Grounded Research (Phase 11)

- Social-package generation is unavailable until the user approves an editorial version
- Research remains off unless the saved brief explicitly enables it and the user explicitly triggers the request
- Grounded research records request date, returned source titles/URLs/citations, and query metadata when supplied
- Local clip claims require transcript/visual evidence; current external claims require saved citations
- Post drafts are editable/copyable but produce no platform credential, publish, scheduling, analytics, or recurring task request
- Provider usage is recorded only from returned exact metadata; absent metadata is represented as absent, not estimated

### Duration-Agnostic Narration and Scaling

- Candidate-relative `2–52` source-offset fixture maps segment `1–12` to source `3–14`
- Missing, mixed, or unknown provider timebase is rejected
- Legacy absolute-time narration records load without being rewritten
- Shorter-than-20-second, approximately 65-second, and greater-than-120-second fixtures support variable semantic segment counts
- Explicit silence longer than 1.25 seconds passes when visually evidenced; any uncovered gap fails
- PCM duration and audible bounds determine scheduled end times and are retained in failure evidence
- Exact generated-text alignment permits word choreography; mismatch/unavailable alignment cannot create guessed word times
- A greater-than-120-second manifest uses multiple ordered bounded windows whose validated union covers the complete candidate
- Missing, duplicated, reordered, hash-mismatched, or out-of-range manifest/context windows fail before provider aggregation
- A deterministic 1,800-second structural fixture proves scalable planning/persistence without requiring one giant provider request or an expensive real render
- A healthy long-running operation survives beyond the old whole-job deadline while a genuinely stalled work unit terminates safely
- Final composed narration duration and rendered video duration equal the candidate duration

## Required Manual Fixture Review

Use short synthetic or licensed fixtures for:

1. One centered talking head with modest movement
2. Two visible people
3. No reliably detected face
4. At least one hard scene cut
5. Speech containing pauses and punctuation
6. A silent or no-audio visual recording

Verify:

- No obvious crop jitter
- No face is accidentally cut off
- Scene cuts do not drag the old crop target into the new scene
- Uncertain scenes use the safe fallback
- Captions fit and remain readable when speech exists
- Spoken words and captions are substantially synchronized when speech exists
- A silent source receives no invented captions or source-audio replacement; any narration is an explicitly approved, displayed-script TTS layer

## Real Six-Minute Acceptance Run

Record in `PROGRESS.md`:

- Source filename and SHA-256
- Duration and source dimensions
- Whisper model and runtime, or a recorded visual-only result when no usable speech exists
- Gemini model identifier and request time
- Number of returned, validated, and deduplicated candidates
- Candidate start/end values before and after correction
- Candidate score breakdowns
- Framing mode for each candidate
- Preview and export validation results
- User Keep/Reject decisions
- Any boundary adjustment
- Final source SHA-256 comparison

## Editorial Acceptance Run

Run this only after the Phase One real-source acceptance gate and an explicit user decision to enter editorial review. Record in `PROGRESS.md`:

- Selected original candidate ID, parent version, source hash, and Phase One start/end boundaries
- Editorial brief choices, including whether grounded research was enabled
- Every user note’s source/candidate timestamp, intent, readiness, and concise content (without secrets)
- Which bounded proxy was used, its source-time interval, and why that interval—not the full source—was needed
- Gemini model identifier, request time, returned exact usage metadata if present, and remote-file deletion result
- Validated editorial action, source start/end, evidence, overlay/caption/audio policy, and any clarification request
- Versioned preview/output paths, ffprobe validation, and source hash comparison
- User approve/reject/return-to-review decision for each version
- For every narration draft: exact script, voice/delivery selection, evidence, research citations when used, WAV path/duration, narrated-preview path, TTS model identifier, returned usage if any, and user approval/rejection
- If research was requested: saved date, citations/URLs, source-supported post drafts, and noted limitations
- Server-restart result proving the local source plus ledger rebuilds the revision context without remote Gemini state

Manual review must verify:

- [ ] Original and candidate/revision source times agree at each saved note
- [ ] The changed start/end follows the submitted notes and preserves one coherent, contiguous idea
- [ ] The new preview is visibly distinct as the new version and does not overwrite the parent
- [ ] Captions remain verbatim and synchronized when speech exists
- [ ] Visual-only overlays state only source-supported visible facts and are not presented as speech
- [ ] Existing audio is clearer/normalized when requested and has no synthesized replacement; an approved narration is clearly a separate TTS layer and is not presented as original speech
- [ ] The narration script is visible, source-grounded, natural in delivery, fits within the clip, and does not clip or overwhelm the source bed
- [ ] The final file plays correctly and the source remains unchanged
- [ ] Post drafts are factual, manually usable, correctly dated/cited when research was enabled, and make no reach promise

The video itself, API key, and sensitive transcript content must not be committed.

## Real Duration-Agnostic Acceptance Run

Run only after all deterministic correction checks pass and the owner authorizes the external call. Use the owner's approximately 65-second continuous source case and record:

- selected source/candidate duration and nonzero source offset when applicable
- every bounded visual/context request window and its complete-coverage proof
- Gemini model and built-in voice; exact returned usage metadata when present
- candidate-relative semantic speech/silence plan and local source-time conversion
- exact PCM duration, audible bounds, alignment result, scheduled bounds, and cache/retry behavior for every speech segment
- final WAV, ASS, preview media facts, source/prior-artifact hash comparison, and human review decision

The run fails if it is rejected at 60 seconds, coerced into four beats, loses later visual sections, fabricates word timing, hides an uncovered gap, exceeds a fixed whole-job timeout while still healthy, or changes the source/prior artifacts. Full-resolution export still requires the existing separate human approval.

## Manual Quality Gate for Each Approved Clip

- [ ] Opening is intelligible without the previous source segment, or visually understandable for a silent source
- [ ] Clip contains one complete idea or payoff
- [ ] Ending is natural and not mid-thought
- [ ] No word is cut at either boundary when spoken words exist
- [ ] Framing protects the important subject or source composition
- [ ] Camera movement is smooth enough not to distract
- [ ] Captions match the spoken content when captions exist
- [ ] Captions stay inside the safe area when captions exist
- [ ] Audio is clear and not clipping when source audio exists
- [ ] Output plays from beginning to end

## Failure Scenarios

Demonstrate useful behavior for:

- Missing `GEMINI_API_KEY`
- Gemini network error
- Malformed Gemini response
- Gemini remote-file deletion attempted after success and failure
- Remote deletion failure produces a visible warning without losing the valid analysis
- FFmpeg failure
- Corrupt source file
- Server restart after transcription
- Boundary edit followed by preview failure
- Rendering requested with no kept candidates
- Narration plan with invalid semantic coverage, out-of-evidence speech, or an exceeded bounded work-unit request budget
- Missing/mixed narration timebase
- Generated-audio alignment mismatch during word-sequence captioning
- Missing/reordered long-output manifest or context window
- Healthy long job crossing the former whole-operation timeout and a distinct genuinely stalled work unit
- Gemini TTS error or unusable returned audio
- Narrated preview render failure
- Attempt to create a narration final without user approval

A useful failure:

- identifies the failed stage,
- does not claim success,
- keeps earlier completed work,
- does not damage the source,
- and offers Retry when retry is valid.

## Final No-Drift Audit

Before requesting user acceptance:

1. Read `GROUNDING-BASELINE.md` and `SCOPE.md` completely.
2. Compare every top-level file and direct dependency with an in-scope requirement.
3. Search for databases, queues, frontend frameworks, remote hosting, publishing, analytics, unbounded MCP access, B-roll, music, voice cloning, and other explicit non-goals.
4. Remove unrequired implementation only when it was created by this build and removal is safe; otherwise report it.
5. Confirm every phase Context Recheck exists in `PROGRESS.md`.
6. Reread `EDITORIAL_PHASE_TWO.md` and compare every implemented editorial, audio, overlay, research, and revision behavior against it.
7. Confirm documents describe the actual delivered behavior and that bounded work-unit controls are not represented as final-output limits.

Any unexplained feature or dependency fails acceptance.
