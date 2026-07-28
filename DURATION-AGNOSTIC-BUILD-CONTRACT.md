# Duration-Agnostic Gemini Workflow — Build Contract

Build-contract candidate: `DABC-001-v0.2`

Controlling grounding candidate: `GB-DA-001-v0.2`

Controlling plan candidate: `DAIP-001-v0.2`

Frozen: 2026-07-28

Build status: **Owner-approved contract — Phase DA-B runtime contract work authorized**

This contract applies only to the duration-agnostic Gemini correction. Its controlling candidates are owner-approved; application changes begin only after governing-document propagation and completion of its build-entry record.

## 1. Build-Entry Re-Grounding Record

Before the first implementation edit, record:

- Original owner instruction rechecked: Complete 2026-07-28 — remove universal output timeframes, retain Gemini voice, fully audit coupled constraints, preserve rollback.
- Approved grounding identity/status rechecked: Complete — `GB-DA-001-v0.2`, owner approved.
- Approved plan identity/status rechecked: Complete — `DAIP-001-v0.2`, owner approved.
- `GROUNDING-BASELINE.md`, `AGENTS.md`, and mandatory documents reread in required order: Complete for DA-B entry; the Phase DA-A diff was then rechecked against them.
- Exact active `BUILD_PLAN.md` subtask: Phase DA-B — add an explicit candidate-relative provider timebase and deterministic local source-time conversion, with backward-readable versioned records and measured timing failure evidence.
- Open blockers: None. `OC-01` through `OC-05` were approved on 2026-07-28; documentation propagation and build-entry evidence remain required gates, not owner-decision blockers.
- Git recovery commit: `b627770`.
- Working branch: `duration-agnostic-gemini-plan`.
- Working-tree state: documentation-only changes in the approved governing/public files plus the three new planning documents; no runtime source, test, dependency, project data, media, server, provider resource, commit, or remote branch has changed.
- Official Gemini TTS/Interactions requirements revalidated: Complete 2026-07-28. The TTS guide documents text-only input/audio-only output, a 32k context window, longer-output drift, and smaller transcript chunks; it does not document generated-word timestamps. Interactions word timestamps are ASR transcription annotations.

Implementation must stop if any identity is missing, superseded, contradictory, or unapproved.

## 2. Exact Success Scenario

Given a valid approximately 65-second source whose saved goal requests one continuous informative video, the application:

1. preserves the source;
2. allows Gemini to select or retain the complete useful interval without a 60-second ceiling;
3. stores all provider timing in candidate-relative coordinates and derives absolute source time locally;
4. builds complete ordered visual evidence using bounded request windows;
5. receives a variable semantic narration plan from Gemini;
6. uses the selected built-in Gemini voice for every speech segment;
7. measures and stores actual PCM/audible timing;
8. optionally aligns words with the existing local transcriber without modifying the audio;
9. composes a candidate-length narration track with explicit speech and intentional-silence coverage;
10. renders captions from measured timing;
11. creates a versioned preview;
12. requires human review before a versioned full-resolution export; and
13. leaves `main`, the source, and prior artifacts available for recovery if the candidate is rejected.

The build is incomplete if only the 65-second fixture passes. Shorter-than-20-second, greater-than-120-second, maximum-source structural, invalid-timebase, alignment-failure, stalled-operation, and prior-project compatibility cases are also required.

## 3. Permitted Scope

The build may modify only the smallest affected contracts and consumers:

| Component | Permitted change |
|---|---|
| `src/resono_clipper/models.py` | Add versioned candidate-relative visual/narration/schedule records; remove total-duration/count caps that prevent scalable persistence; retain strict validation and legacy readers |
| `src/resono_clipper/select.py` | Remove universal 20–60 prompt/validator rules; add source-contained outcome rationale; retain Gemini selection and local deterministic correction |
| `src/resono_clipper/review.py` | Remove universal 20–60 adjustment rule; retain source, order, word-snap, and targeted invalidation checks |
| `src/resono_clipper/revise.py` | Remove universal 20–60 revision rule; consume ordered bounded context windows; retain evidence, hash, identity, contiguity, and user-triggered rendering |
| `src/resono_clipper/editorial.py` | Turn the existing 120-second context maximum into a per-window rule with complete ordered coverage |
| `src/resono_clipper/frame_manifest.py` | Create complete scalable local manifests and bounded request windows; retain local-only frame extraction and stable evidence |
| `src/resono_clipper/reframe.py` | Process duration-scaled scene/face analysis as bounded reusable work units while preserving tracked-crop safety and the existing fit-blur fallback |
| `src/resono_clipper/narration.py` | Replace fixed beats and guessed timebase with semantic segments, Gemini TTS chunks, exact measurement, alignment validation, deterministic scheduling, complete failure evidence, and scalable request accounting |
| `src/resono_clipper/captions.py` | Consume scheduled measured segment/word timing; retain the existing treatment and safety rules |
| `src/resono_clipper/quality.py` | Sample bounded representative windows across the complete output while retaining exactly one critique per explicit action |
| `src/resono_clipper/render.py` | Consume complete scheduled audio and duration-aware operation safety; retain local FFmpeg-only execution and versioned atomic output |
| `src/resono_clipper/config.py` | Add only documented timeout/work-unit settings if required; no provider or infrastructure settings |
| `src/resono_clipper/app.py` | Preserve routes where possible; expose truthful progress/failure fields needed by the existing page |
| `src/resono_clipper/static/` | Remove fixed-duration language and display duration/chunk/progress/timing results without adding a new screen or editor |
| `tests/` | Add boundary, scaling, migration, failure, timeout, integration-seam, and regression coverage |
| Governing/public Markdown | Propagate only approved behavior, evidence, limitations, and progress |

No new direct dependency is permitted. No new process, provider, route family, screen, storage system, or framework is presumed necessary.

## 4. Required Behavior

### 4.1 Output-duration policy

- A candidate or revision is valid when its times are finite and satisfy `0 <= start < end <= source_duration`.
- The output must be one contiguous source interval unless a future owner-approved scope change explicitly permits non-contiguous editing.
- Selection must follow saved goal, destination, complete-thought or complete-visual boundaries, and source evidence.
- Selection cardinality and boundaries follow the saved user goal. When the saved goal explicitly requires one continuous video, selection must return exactly one contiguous candidate and may trim only genuinely unnecessary material at the source edges with a visible reason. Other projects may request multiple highlights. No universal full-source or shortened-output rule is permitted.
- Speech-dense long sources must use bounded ordered transcript evidence with deterministic source-time coverage; the complete transcript cannot be copied blindly into one request when it exceeds the request contract.
- Local code may correct to actual speech/visual boundaries but may not impose a universal duration target.
- The existing source maximum remains 1,800 seconds.

### 4.2 Canonical timebase

- Every new Gemini narration/director timing field is candidate-relative.
- The strict request and response schema names the timebase; absent or different values fail.
- Absolute source times are derived locally using the selected version's immutable source start.
- Audio timing is relative to the generated segment or final composed track and is never accepted as source timing.
- No code path may infer timebase from whether numeric values fit inside candidate duration.
- Persisted legacy absolute-time narration records remain readable through an explicit legacy-version adapter.

### 4.3 Visual evidence

- The local manifest covers the entire candidate contiguously.
- Stable section identifiers may scale beyond two digits.
- The total local section count is driven by meaningful changes and necessary coverage, not by a global maximum of eight.
- Each Gemini request remains bounded to an approved number of ordered section images and at most the existing per-window context duration.
- Adjacent windows share a stable overlap anchor or equivalent local continuity proof.
- Local aggregation rejects missing, duplicated, reordered, hash-mismatched, or out-of-range windows.
- Remote context is temporary; the local manifest and saved structured observations remain authoritative.

### 4.4 Semantic narration plan

The new provider contract must return a variable ordered sequence. It must distinguish:

- a **speech segment**, with candidate-relative evidence interval, ordered section IDs, visible action, exact spoken text, caption treatment, and source-supported rationale; or
- an **intentional-silence segment**, with candidate-relative interval, ordered section IDs, visible action, and a nonblank reason.

The plan must cover the candidate from start to end with ordered, non-overlapping, contiguous semantic intervals. A speech interval defines where its meaning is visually valid; it does not claim that Gemini already knows the returned PCM duration.

The plan must not require:

- exactly four segments;
- 9–11-second segment durations;
- 17–19 words per segment;
- continuous talking;
- a 1.25-second maximum silence;
- a total 600-character script;
- a total 120-second audio track;
- a maximum of eight total sections; or
- a maximum of eight initial TTS calls independent of segment count.

### 4.5 Gemini TTS

- Gemini is the only synthetic voice provider.
- Each speech segment is one semantic TTS unit unless provider revalidation requires a still-smaller subchunk.
- The prompt clearly separates style instruction from exact spoken text.
- Initial request allowance equals the number of validated uncached speech units.
- Correction allowance is separately bounded, disclosed, and cannot become infinite.
- Unchanged exact text/voice/delivery units reuse cached PCM.
- Empty, malformed, text-token, provider-rejected, or undecodable responses fail that unit safely.
- The system stores provider usage only when returned and never stores secrets or provider interaction IDs.

### 4.6 Measurement and alignment

- PCM duration is calculated exactly from bytes and audio format.
- Audible start/end is measured locally with a documented signal threshold and is stored separately from full buffer duration.
- Leading/trailing trimming, if used, may remove only measured padding and may not remove internal expressive pauses.
- The existing Faster Whisper adapter may transcribe the finished segment solely for timing.
- Alignment must verify normalized ordered token coverage against the exact requested spoken text.
- Word timings are accepted only when monotonic, in bounds, and sufficiently complete under an approved deterministic rule.
- Failed alignment leaves Gemini PCM unchanged.
- Word-sequence captions require successful alignment.
- Phrase/no-caption modes remain available without fabricated word timing.

### 4.7 Deterministic schedule

- The scheduler uses measured audio, not estimated words, to produce final audio placement.
- Scheduled speech must fit inside its source-supported semantic interval.
- Actual scheduled audio intervals may not overlap or exceed candidate duration.
- Any interval without audible speech is materialized as explicit scheduled silence with its visual source/reason.
- No global silence-duration threshold decides correctness.
- An uncovered interval, missing reason, invalid ordering, or audio/evidence mismatch fails before render.
- When measured speech does not fit its semantic interval, the correction input includes the exact segment ID, evidence interval, PCM duration, audible bounds, and overflow. Gemini must return a complete revised plan.
- Source video is never stretched to conceal a timing mismatch.

### 4.8 Captions

- Caption timing is derived from the final schedule.
- `none` emits no event.
- `word_sequence` requires accepted word alignment.
- `phrase` may use accepted aligned phrase bounds; when alignment is unavailable, it uses the measured full speech-segment interval and is identified as phrase-level timing.
- `hold_to_beat_end` is renamed if necessary to remove the obsolete “beat” contract, but retains its owner-approved visual treatment semantics.
- Caption text remains exact text from its speech segment, safely escaped, readable, bounded, source-supported, and removed at its declared end.

### 4.9 Rendering and persistence

- The composed audio track duration equals candidate duration within a documented media tolerance.
- Preview and approved export durations equal the candidate duration within that tolerance.
- Every artifact is versioned and atomically renamed only after validation.
- Existing sources, candidates, manifests, narration drafts, previews, quality reviews, and outputs are never overwritten.
- A failure record is written only with sanitized local facts and must include actual timing measurements already obtained.
- Existing saved projects load without destructive migration.
- Scene detection and face sampling for long candidates run in bounded resumable windows with cached results and a safe fallback; a single opaque 4-fps pass over the full maximum-duration source is not acceptable.

### 4.10 Operational safety

- Remote polling, deletion attempts, correction turns, browser backoff, and per-unit subprocess timeouts remain bounded.
- Whole-job limits must scale by explicit work units or be replaced by resumable per-unit limits with a documented hard safety ceiling.
- Operation state records heartbeat, current unit, total units, completed units, and safe retry point.
- A healthy heartbeat prevents a long valid job from being classified as stalled solely because its candidate is long.
- A stalled unit terminates, retains prior valid units, removes only its own safe temporary output, and offers retry.
- One operation at a time remains mandatory.

## 5. Invariants

These cannot be relaxed to make the duration tests pass:

- Original source bytes and hash remain unchanged.
- Gemini receives only the disclosed bounded proxy/images/context.
- Remote temporary-file deletion is attempted after success and failure.
- API keys remain environment-only and absent from files/logs.
- Gemini returns strict data and never executes a command.
- Local FFmpeg remains the sole media execution path.
- One Python process, one vanilla page, local JSON, and one active operation remain.
- No provider action begins from navigation, polling, review display, or local save.
- Human approval remains required for full-resolution output.
- Old artifacts and revision lineage remain reviewable.
- No claim of virality, provider-native TTS word timing, or unlimited provider capacity is introduced.
- No dependency, provider, framework, database, queue, cloud storage, publishing, account, or MCP capability is added.

## 6. Allowed Implementation Discretion

The implementing agent may choose narrow details only when all required behavior and invariants remain true:

- exact version numbers/names for new JSON contracts;
- internal class/function names;
- signal threshold and media tolerance after fixture-based validation;
- bounded manifest-window size at or below current provider payload needs;
- overlap-anchor strategy;
- work-scaled timeout formula and hard ceiling;
- token-normalization details for alignment;
- whether legacy normalization occurs at read time or through an explicit in-memory adapter;
- exact UI wording that truthfully explains the same behavior.

Every such choice must be recorded in `PROGRESS.md` with its test and reason. A choice that changes product behavior, provider, dependency, user control, privacy, source maximum, or acceptance evidence is not discretion; it requires owner authorization.

## 7. Labeled Assumptions and Unknowns

| ID | Item | Classification | Build treatment |
|---|---|---|---|
| `A-01` | Existing Faster Whisper alignment can map the selected Gemini voice accurately enough for optional word choreography | Hypothesis | Test with deterministic and real Gemini PCM; phrase-level fallback remains mandatory |
| `A-02` | Semantic chunk boundaries can preserve acceptable voice continuity with the same Gemini voice/delivery prompt | Hypothesis | Evaluate joins in real 65-second acceptance; do not hide audible discontinuity |
| `A-03` | Existing FFmpeg render path scales beyond 120 seconds once timeout handling is corrected | Hypothesis supported by generic command construction | Validate 130-second deterministic preview/export |
| `U-01` | Exact owner meaning of “no timeframe” | Resolved owner decision | `OC-01`: no universal output limit inside the retained positive, at-most-30-minute source boundary |
| `U-02` | Owner acceptance of local alignment as measurement rather than replacement voice | Resolved owner decision | `OC-02`: permitted with the existing Faster Whisper dependency; it cannot alter Gemini PCM |
| `U-03` | Owner preference for explicitly justified natural pauses | Resolved owner decision | `OC-03`: explicit evidenced silence is valid; uncovered timeline holes are not |
| `U-04` | Cost authorization beyond one real 65-second acceptance | Controlled future decision | `OC-05`: use deterministic structural evidence; do not perform extra real calls without separate authorization |

## 8. Required Test Contract

### 8.1 Unit and model tests

- Candidate-relative/source-time conversion with nonzero source start.
- Rejection of absent, mixed, non-finite, reversed, overlapping, out-of-range, and unknown timebase values.
- Backward reading of current candidate, manifest, narration, correction, and ledger fixtures.
- Scalable manifest IDs and complete multi-window coverage.
- Variable zero/one/many speech segments as allowed by the plan and narration choice.
- Explicit intentional-silence coverage.
- PCM duration and audible-bound measurement.
- Alignment token normalization, success, partial mismatch, reordered words, missing words, and invalid timing.
- Phrase fallback and word-sequence rejection on alignment failure.
- Scheduler fit, overflow, overlap, uncovered range, and source-evidence mismatch.
- Failure record includes actual measured facts.
- Segment-derived provider budget and cache reuse.
- Work-scaled timeout/heartbeat/stall behavior.

### 8.2 Service tests with fakes

- Selection accepts 5s, 19s, 65s, 130s, and 1,800s candidates.
- Review/revision accept the same valid ranges.
- Long context is windowed and every fake Gemini request is bounded.
- Long transcript evidence is windowed/compacted with complete source-time coverage and every fake Gemini request remains bounded.
- Long framing analysis reports bounded scene/window progress, reuses completed units, and retains the safe fallback.
- Variable semantic plan produces one continuous candidate-length WAV.
- Exact fake PCM lengths control schedule results.
- A planned silence longer than 1.25 seconds succeeds when covered and justified.
- The old sanitized 1.4-second failure fixture no longer fails for the wrong reason.
- An unplanned 0.5-second hole fails despite being shorter than 1.25 seconds.
- A TTS overflow triggers one bounded structured correction and reuses unchanged PCM.
- A provider failure affects only the current unit and preserves completed units.
- Restart resumes from persisted units without duplicate calls.

### 8.3 Media integration tests

- 5-second local preview.
- 65-second local preview with multi-segment PCM and captions.
- 130-second local preview and approved export.
- ffprobe verifies dimensions, codecs, streams, and duration.
- ASS events remain ordered and within candidate duration.
- Source hash is identical before and after.

### 8.4 API/UI tests

- No fixed 20–60/four-beat wording.
- Duration, chunk progress, failure, alignment fallback, preview, and approval are truthful.
- Browser refresh does not duplicate a job.
- Review-once remains critique-only.
- Full-resolution export remains approval-only.

### 8.5 Real external acceptance

Only after all local checks pass and the owner explicitly starts the call:

- Use the real approximately 65-second continuous source.
- Record disclosure and selected candidate boundaries.
- Confirm Gemini director receives bounded ordered frame windows.
- Confirm every TTS call uses the approved Gemini model/voice.
- Inspect segment joins, narration/visual correspondence, natural pauses, caption timing, and closing.
- ffprobe the preview.
- Preserve source/prior artifact hashes.
- Record owner approval, rejection, or requested correction separately from automated success.

No real 30-minute provider run is implied.

## 9. Negative Repository Scan

Before build acceptance, every active occurrence of the following must be either removed or explicitly classified as a per-unit test/safety value:

- `MIN_CLIP_SECONDS = 20`
- `MAX_CLIP_SECONDS = 60`
- “20–60”
- “exactly four”
- `len(...beats) != 4`
- `9.0 <= ... <= 11.0`
- `17 <= ... <= 19`
- `> 1.25` narration-gap gates
- total narration script `600` characters
- total narration words capped at `120`/`200`
- global narration share fixed at `90%`
- complete draft audio capped at `120`
- complete manifest/plan/usage/history capped at `8`
- fixed `MAX_TTS_REQUESTS_PER_DRAFT = 8`
- one 120-second context treated as the whole output
- one full source transcript copied into an unbounded selection prompt
- one opaque full-candidate 4-fps framing pass
- whole-job 900-second timeout without duration/work scaling

The scan must not blindly remove unrelated UI dimensions, score ranges, retry limits, per-unit request limits, or the 1,800-second source boundary.

## 10. Build and Review Procedure

For each implementation phase:

1. Re-read the approved baseline, active/earlier plan phases, and required repository documents.
2. State the exact success scenario and affected components.
3. Confirm no blocker or owner decision changed.
4. Implement the smallest complete vertical change.
5. Run focused positive, boundary, negative, and regression tests.
6. Record commands, results, decisions, and artifacts in `PROGRESS.md`.
7. Freeze the phase candidate commit.
8. Review the complete diff from a requirements perspective separated from coding.
9. Classify findings as implementation defect, approved correction, or new design.
10. Fix defects; route new design to the owner.
11. Repeat tests and no-drift review.
12. Do not begin the next phase until the current gate passes.

The final review must compare:

- implementation diff against this contract;
- dependency diff against the no-new-dependency rule;
- every active limit against `GROUNDING-BASELINE.md` Section 8, `TC-01` through `TC-31`;
- persisted artifacts against backward compatibility;
- runtime evidence against the exact success scenario; and
- branch recovery against `b627770`.

## 11. Rollback and Reversal

### Before merge

- `main` remains at `b627770`.
- All implementation occurs on the dedicated branch.
- Each phase ends in a reviewable commit only after its gate passes.
- No destructive migration runs over existing project JSON or media.
- New schema artifacts use new versions/paths.

### If a phase fails

- Stop at the failing phase; do not continue to make it appear complete.
- Preserve sanitized failure evidence and prior valid artifacts.
- Revert the phase commit on the feature branch or create a clean worktree at the last passing commit.
- Never delete `work/`, `outputs/`, source videos, or prior drafts as part of code rollback.

### If real acceptance fails

- Record whether the failure is implementation, provider variability, plan quality, or owner quality rejection.
- Do not merge.
- The known-good application remains available from `main` at `b627770`.
- Any retry or design correction requires a new frozen candidate when behavior changes materially.

### Before owner-approved merge

- Start and test a clean worktree at `b627770`.
- Start and test the exact feature candidate.
- Demonstrate that switching code candidates does not mutate source/prior artifacts.
- Present functionality, execution readiness, residual blockers, and owner acceptance separately.

## 12. Candidate Review

Review perspective: evaluate this contract against the owner request, `GB-DA-001-v0.2`, `DAIP-001-v0.2`, current code evidence, and official Gemini requirements.

Findings and dispositions:

- The contract does not interpret “duration-agnostic” as infinite source or infinite execution.
- Provider quality limits are handled by chunking without truncating final output.
- Gemini voice quality is preserved; alignment cannot alter PCM.
- Timebase inference is prohibited.
- Silence correctness is based on explicit coverage, not an arbitrary duration threshold.
- Long visual context is complete locally and bounded remotely.
- Existing projects and artifacts receive additive/read-compatible treatment.
- Test success does not substitute for owner quality acceptance.
- Rollback preserves runtime data and keeps `main` untouched.
- No new dependency or platform capability is required.

Build-contract quality: **Complete owner-approved candidate.**

Execution readiness: **Phases DA-B through DA-D passed deterministic gates; Phase DA-E is authorized.**

Owner acceptance: **Approved 2026-07-28.**

## 13. Build Acceptance Record

Approved grounding identity: `GB-DA-001-v0.2`.

Approved plan identity: `DAIP-001-v0.2`.

Approved build-contract identity: `DABC-001-v0.2`.

Implementation candidate commit: `3264e350986880caa778709e8d7fc59b553a4538`.

Automated evidence: 150 deterministic tests pass after refreshed DA-H corrections; JavaScript syntax, diff whitespace, dependency/config/launcher diff, secret/private-key scan, and machine-path scan pass.

Real external evidence: The original owner-authorized 65.28-second run exposed uncovered measured speech tails. The refreshed authorized run now renders one continuous Gemini-voiced, captioned preview with six measured speech intervals and six explicit caption-free quiet tails whose ordered union covers the complete candidate. Direct-video verification accepted all six contemporaneous claims, ffprobe reports 65.284 seconds with H.264/AAC streams, and the source hash remains unchanged. See `DA-H-RG-001` and `DA-H Refreshed Live Acceptance` in `PROGRESS.md`.

Residual blockers: no internal schedule/grounding blocker remains. Owner visual/audio quality review and the separate full-resolution approval remain pending. Provider quality/availability and unavailable exact generated-word alignment remain disclosed limitations.

Final build acceptance: **INTERNAL GATES PASS; OWNER REVIEW PENDING — do not merge or export full resolution without owner direction.**

## 14. Mandatory Phase 03 Build Prompt

Authoritative source: owner-supplied `PHASE-03-BUILD-PROMPT.md`

The following build prompt applies in full to every implementation action governed by this document:

> Before creating, generating, modifying, refactoring, or deleting code or another implementation artifact, re-ground on the original owner instruction, governing baseline, locked decisions, active phase, and open blockers, then state the exact success scenario, permitted scope, planned or affected components and interfaces, and acceptance evidence for this build step. Freeze a build contract that separates required behavior, invariants, applicable external requirements, allowed implementation discretion, labeled assumptions, unresolved unknowns, positive and negative tests, and rollback or reversal. Resolve material ambiguity through the proper owner or authority, and use the narrowest reversible choice for nonmaterial implementation details while recording its reasoning. Implement the smallest complete vertical addition or change in dependency order, preserving controlled contracts, data and security boundaries, current-phase scope, and unrelated user work, while recording adjacent improvements as separate proposals. Keep tests anchored to approved behavior, run boundary, failure, and regression cases, and compare the complete implementation diff and dependency changes with the frozen build contract before continuing. Freeze a versioned candidate artifact and review it from the original requirements and governing baseline using a perspective separated from coding, classifying findings as implementation defects, approved corrections, or new design requiring owner authorization. Propagate authorized changes through code, tests, migrations, configuration, generated artifacts, documentation, evidence, and rollback, build and verify the exact candidate in its intended environment, and report functionality, execution readiness, residual blockers, and owner acceptance separately.

## 15. Phase DA-D Anti-Drift Review Gate — 2026-07-28

Review contract identity: `DA-D-RG-001`.

Review perspective: **Internal self-review.** This is not represented as an independent external expert review or owner acceptance. The knowledge-graph diff overlay was used to separate the review traversal from the coding sequence and identify one-hop dependents across API, AI services, local media, data contracts, and tests.

Authority and candidate:

- Original owner request: remove timeframe-bound behavior, retain Gemini voice, identify every hidden time/count constraint, preserve rollback, and use the approved drift-protection documents.
- Governing baseline: `GB-DA-001-v0.2`.
- Locked plan/build identities: `DAIP-001-v0.2` and `DABC-001-v0.2`.
- Active candidate: uncommitted `duration-agnostic-gemini-plan` worktree relative to rollback commit `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- Reviewer authority: verify and correct implementation defects inside approved DA-D behavior; do not introduce a provider, framework, process, page, dependency, or semantic narration design assigned to DA-E.

Required DA-D outcomes:

- A complete local manifest may contain one or more sections and is never globally truncated to eight.
- Independent image/video provider work units remain bounded while their validated ordered union covers the complete selected interval.
- A 120-second value is only a per-video-window safety limit.
- Transcript evidence is bounded and distributed across the complete timeline.
- Missing, duplicate, reordered, source-hash-mismatched, foreign, or out-of-range evidence fails before final aggregation.
- Remote context is temporary; local source hash, manifest, timecodes, notes, and artifacts reconstruct the work after restart.
- Existing saved schema records load through defaults without an automatic read migration.

Failure criteria:

- Any whole-output rejection at eight sections or 120 seconds.
- Multiple bounded files sent together in one effectively unbounded provider request.
- Later windows or transcript regions silently omitted.
- Aggregation that depends on an earlier remote interaction rather than validated local results.
- Prior source or approved artifacts overwritten.
- Tests that only rename limits without exercising greater-than-120-second payload structure and negative cases.

Findings and dispositions:

1. `DA-D-RG-F01` — **High, correction.** The first editorial implementation split long context into files but uploaded all files in one provider interaction. That preserved a whole-request duration dependency and violated the bounded-request requirement. Corrected by independent one-video window analyses, immediate per-file cleanup, exact response identity/range validation, and a text-only final aggregation from local results.
2. `DA-D-RG-F02` — **High, correction.** Narration and editorial prompts could repeat an unbounded full local transcript even after video/frame windowing. Corrected with deterministic verbatim transcript samples distributed from opening through closing, with separate per-editorial-window evidence and explicit compaction labels.
3. `DA-D-RG-F03` — **High, correction.** The image quality critic still sent every rendered frame in one request after the manifest ceiling was removed. Corrected by the same validated 8/8/3-style manifest windows and deterministic aggregation of window grades, rubric minima, findings, summaries, and provider usage.
4. `DA-D-RG-F04` — **Medium, correction.** A positive short interval could produce one manifest section, but the old opening-plus-closing validators required two different labels. Corrected by allowing a one-section opening record while retaining opening/closing validation for multi-section manifests.
5. `DA-D-RG-F05` — **Medium, correction.** Long-window aggregation payloads and narration transcript context could grow unnecessarily near the documented provider context boundary. Corrected by compact validated aggregation keys, 120-character window summaries, and a 240-line complete-timeline narration transcript evidence budget.
6. `DA-D-RG-F06` — **Medium, correction.** The browser still described editorial context as one “small” upload and did not show exact windows. Corrected by using the existing disclosure endpoint to display every ordered source range before the user starts resolution; no screen or workflow was added.

Trace and objective evidence:

- Manifest behavior: `SourceFrameManifest` → `frame_manifest.manifest_windows`/validation → narration and quality clients → complete/restart/negative tests in `tests/test_frame_manifest.py`.
- Editorial behavior: `ContextSelection` → deterministic 120-second overlapping `ContextWindow` records → exact API/browser disclosure → independent Gemini window analysis → local aggregation → persisted proxy-path list and revision validation.
- Positive fixtures: 136 seconds / 17 sections produce three 8/8/3 image requests; 250 seconds produces 10–130, 125–245, and 240–260 editorial windows; service routing proves a 140-second context becomes two independent requests.
- Negative fixtures: missing, duplicate, reordered, hash-mismatched, foreign, and out-of-range window data fail; remote deletion is exercised after success and failure.
- Regression evidence: 126 tests passed; Python compile, JavaScript syntax, and `git diff --check` passed; dependency/config diff is empty.
- Affected one-hop components reviewed from the baseline knowledge graph: captions, configuration, interview, media intake, project persistence, reframing, rendering, transcription, shared fixtures, and the API entry layer.
- Rollback: `main` remains at `b627770`; no source video, prior output, database, dependency, or destructive migration was changed.

Residual unknowns and acceptance separation:

- Objective deterministic validation: passed for DA-D.
- Semantic quality: not yet tested against the owner’s saved failed run.
- Execution readiness: DA-D is ready; DA-E fixed-beat replacement remains required before the live narration workflow can be duration-agnostic.
- External validation: pending the owner-authorized live run after the remaining deterministic phase gates.
- Owner acceptance: not claimed.

Review result: **DA-D passed after corrections. Phase DA-E is the next authorized subtask.**

## 16. Phase DA-E Anti-Drift Review Gate — 2026-07-28

Review contract identity: `DA-E-RG-001`.

Review perspective: **Internal requirements review**, separated from the implementation pass. It does not claim owner quality acceptance or a real Gemini result.

Candidate and authority:

- Grounding: `GB-DA-001-v0.2`.
- Plan/build: `DAIP-001-v0.2`, `DABC-001-v0.2`.
- Rollback: `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- Exact scope: variable semantic Gemini narration, explicit silence, bounded TTS work, exact PCM measurement/reuse, truthful optional word alignment, and complete deterministic composition.

Pass requirements:

- No final-output beat count, word quota, silence threshold, TTS-call total, or persisted-audio duration ceiling.
- New provider time is schema-versioned and candidate-relative; legacy absolute records remain readable only.
- Every instant is covered by ordered speech or visibly justified intentional silence.
- Gemini is the only voice generator; local processing does not time-stretch its PCM.
- Word choreography uses only exact locally validated segment alignment.
- Complete audio has the exact candidate duration and source/prior artifacts remain unchanged.

Findings:

1. The fixed four-beat/schema/request/audio ceilings were active implementation defects against the approved correction and were removed.
2. Evenly divided fallback word timing was an implementation defect; it now becomes one measured phrase event.
3. Local `atempo` changed Gemini PCM before the final measurement. This was removed to preserve the chosen voice exactly.
4. Whole-script ASR equality did not prove correct interval assignment. Validation now checks each speech segment and explicit silence independently.
5. Fixed-total request disclosure was stale. It now reports one request per speech segment per plan attempt and exact cache reuse.

Objective result:

- 5/65/130-second variable plans, explicit silence, gap/overlap, empty audio, budget, legacy, nonzero-offset, alignment, caption-fallback, service, API, and provider-schema tests pass.
- Full suite: 132 passed; compile, JavaScript syntax, and diff whitespace checks pass.
- No dependency/config/launcher/provider/process/page change exists.

Acceptance separation:

- Deterministic DA-E behavior: passed.
- DA-F local work-unit timeout/progress behavior: pending.
- DA-G complete compatibility/integrity evidence: pending.
- Owner-authorized real approximately 65-second Gemini run: pending until deterministic gates pass.
- Owner quality acceptance: not claimed.

Review result: **DA-E passed. Phase DA-F is the next authorized subtask.**

## 17. Phase DA-F Anti-Drift Review Gate — 2026-07-28

Review contract identity: `DA-F-RG-001`.

Review perspective: **Internal requirements review**, separated from implementation. It does not claim owner quality acceptance or a real Gemini result.

Candidate and authority:

- Grounding: `GB-DA-001-v0.2`.
- Plan/build: `DAIP-001-v0.2`, `DABC-001-v0.2`.
- Rollback: `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- Exact scope: bounded framing work, work-scaled media/provider limits, durable progress/cancel/retry, and atomic output/source integrity.

Findings:

1. Fixed 900-second media deadlines were active operational defects for healthy long work. They were replaced with duration-scaled limits and explicit hard safety ceilings.
2. Whole-candidate 4-fps face analysis was opaque and did not expose a safe cancellation boundary. It now runs in consecutive windows no longer than 30 seconds and persists window progress.
3. Codec/dimension validation alone did not prove that a completed render covered the selected interval. ffprobe now verifies expected duration within 0.10 seconds before atomic publication.
4. Retry repeated work beyond the last completed stage even when an earlier candidate preview had been safely validated and published. Candidate artifacts are now reusable safe boundaries.
5. The existing operation record did not expose current-unit or cooperative cancellation state. Backward-defaulted fields now persist both without rewriting legacy records.
6. A stopped retryable operation initially accepted a meaningless cancellation request; the endpoint now rejects it.

Objective result:

- A 130-second candidate produces five exact framing windows and receives preview/full render limits of 1,040/1,560 seconds.
- A simulated render timeout removes its temporary artifact and returns a retryable failure; a wrong-duration output is rejected before publication.
- Cancellation stops before the next bounded unit and survives save/reload; retry skips a validated prior preview.
- The source and an existing export remain byte-identical while the next available versioned output is created.
- Full suite: 141 passed; Python compilation, JavaScript syntax, and diff whitespace checks pass.
- No dependency/config/launcher/provider/process/page/database/queue/publishing expansion exists.

Acceptance separation:

- Deterministic DA-F behavior: passed.
- DA-G complete compatibility/integrity evidence: pending.
- Owner-authorized real approximately 65-second Gemini run: pending until DA-G passes.
- Owner quality acceptance: not claimed.

Review result: **DA-F passed. Phase DA-G is the next authorized subtask.**

## 18. Phase DA-G Anti-Drift Review Gate — 2026-07-28

Review contract identity: `DA-G-RG-001`.

Review perspective: **Internal self-review**, applying the owner-supplied Phase 02 review prompt. This is not external expert review or owner acceptance.

Authority and exact outcome:

- Owner instruction: the saved approximately 65-second video must not be cut into 40-second sections; it may receive only optional light edge trimming and must remain one continuous informative Part 1 video.
- Grounding: `GB-DA-001-v0.2`, especially observable success item 2.
- Plan/build: `DAIP-001-v0.2` Phase H and `DABC-001-v0.2` exact success scenario.
- Candidate: complete uncommitted feature-branch diff against `b627770bdc79a62f73c2884be4cbacae7b122db4`.
- Reviewer authority: identify and correct implementation defects already required by user-directed duration and the saved one-continuous-output behavior; no new product design or capability.

Critical findings:

1. `DA-G-RG-F01` — The generic selection prompt did not make the saved one-video/no-slicing instruction controlling, and local validation did not reject multiple candidates under that user-specific plan.
2. `DA-G-RG-F02` — The first correction overreached by forcing exact `0..source_duration` endpoints. The owner rejected this because duration and boundary choice must remain user-dependent and the saved plan permits justified edge trimming. That exact-endpoint policy was removed before candidate freeze.

Correction and counterexamples:

- Explicit saved one-continuous-output language now produces a hard provider instruction for exactly one contiguous candidate, with no preset duration.
- Gemini may trim only unnecessary setup/stopping material at the source edges and must explain it; local code retains finite, source-contained, contiguous validation and rejects multiple candidates.
- Local code does not invent endpoints or add an arbitrary numeric definition of “light”; the user reviews the proposed boundaries.
- Generic continuity language and an unrelated instruction not to cut spoken words do not activate this policy.
- The original failed project remains intact; the acceptance run uses a separate local project/candidate.

Whole-candidate review result:

- 146 deterministic tests pass, including short/65/130/1,800-second structure, explicit silence, alignment failure, long complete evidence, work-scaled timeouts, stall/cancel/retry, duration validation, compatibility, and artifact integrity.
- Compile, JavaScript, whitespace, dependency, launcher, secret, private-key, machine-path, ignored-data, branch, and rollback checks pass.
- No derived test result is treated as authority for an endpoint decision; the owner’s saved instruction establishes one continuous output, while the owner’s correction preserves project-specific boundary discretion.

Acceptance separation:

- Objective deterministic validation: passed.
- Semantic real-video quality: pending the owner-authorized DA-H run.
- Execution readiness: passed for the frozen deterministic candidate.
- External validation: pending.
- Owner acceptance: pending.

Review result: **CONTINUE to DA-H only after freezing the candidate commit.**
