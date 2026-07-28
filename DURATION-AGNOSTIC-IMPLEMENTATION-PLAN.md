# Duration-Agnostic Gemini Workflow — Implementation Plan

Plan candidate: `DAIP-001-v0.2`

Controlling grounding candidate: `GB-DA-001-v0.2`

Frozen: 2026-07-28

Plan quality: **Reviewed candidate**

Execution readiness: **Phase DA-A complete; Phase DA-B runtime contract work authorized**

Owner acceptance: **Approved 2026-07-28**

The owner approved this plan after requiring the complete Phase 03 build prompt in every planning document. Runtime code changes remain gated until the approved decisions are propagated to the governing documents and the build-entry record passes.

## 1. Planning Goal

Deliver the smallest complete correction that removes universal output-duration assumptions while retaining Gemini voice quality, deterministic local execution, bounded provider calls, source preservation, one-operation processing, human review, and a safe Git rollback.

The plan separates three concepts that the current implementation mixes:

1. Final output duration is an outcome decision and may span any positive interval inside the source.
2. Provider requests are bounded chunks that collectively cover the complete output.
3. Local/remote timeouts are safety controls for resumable work units, not output eligibility.

## 2. Controlling Decisions and Preconditions

The following baseline items control every phase:

- Objective and success: `GROUNDING-BASELINE.md` Sections 4 and 5.
- Controlled terminology: Section 3.
- Duration/scaling audit: Section 8, `TC-01` through `TC-31`.
- Scope exclusions: Section 6.
- Dependency order: Section 9.
- Stop/failure conditions: Section 10.
- Owner confirmations: Section 11, `OC-01` through `OC-05`.

Build entry is prohibited until:

- the owner has approved a specific `GROUNDING-BASELINE.md` candidate;
- that candidate is the first mandatory read in `AGENTS.md`;
- `SCOPE.md` authorizes the exact correction;
- `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, README guidance, and `PROGRESS.md` no longer contradict it;
- the working tree and rollback commit have been verified again; and
- the build contract cites the approved baseline and plan identities.

## 3. Change Classification

| Proposed work | Classification | Authority needed |
|---|---|---|
| Reproduce and document every fixed duration/count/timeout constraint | Verification | Existing owner audit request |
| Correct the source-time/candidate-time heuristic | Implementation correction | Approved baseline and governing-document propagation |
| Persist actual PCM/audible measurements in failure records | Implementation correction | Approved baseline and governing-document propagation |
| Remove 20–60-second validation from selection, review, and revision | Product-contract correction | Owner-approved `OC-01` and scope update |
| Replace four fixed beats with variable semantic segments | New design required to satisfy the correction | Owner-approved baseline |
| Add explicit speech and intentional-silence timeline records | New design required to satisfy the correction | Owner-approved `OC-03` |
| Use existing Faster Whisper only for generated-audio alignment | New use of an existing approved seam | Owner-approved `OC-02` |
| Page complete visual context into bounded Gemini requests | New design required to scale current behavior | Owner-approved baseline |
| Scale TTS request budgets and operational timeouts by work units | New design required to scale current behavior | Owner-approved `OC-04` |
| Add another TTS provider/model or infrastructure service | New scope | Not authorized |

## 4. Target Workflow

The target dependency flow is:

```text
saved goal + source
        |
        v
Gemini selects a complete source-supported interval
        |
        v
local word/visual boundary correction
        |
        v
complete local visual manifest
        |
        v
bounded ordered frame windows -> Gemini semantic narration plan
        |
        v
Gemini TTS per semantic speech segment
        |
        v
local PCM measurement + existing local word alignment
        |
        v
deterministic speech/silence schedule and captions
        |
        v
local preview -> human review -> approved local export
```

No Gemini response controls a command, path, subprocess, or final approval.

## 5. Phase Plan

### Phase A — Approve and Propagate Grounding

Purpose: make the owner-approved interpretation authoritative before implementation.

Deliverables:

- Owner response recorded against `OC-01` through `OC-05`.
- Approved `GROUNDING-BASELINE.md` candidate identity and timestamp.
- `AGENTS.md` updated so the approved baseline is the first mandatory read.
- `SCOPE.md` updated first with the duration-agnostic outcome, Gemini-only voice boundary, explicit timing terms, and non-goals.
- Dependent corrections in `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, `EDITORIAL_PHASE_TWO.md`, `ACCEPTANCE.md`, README/docs, and `PROGRESS.md`.
- A new exact unchecked build subtask in `BUILD_PLAN.md`; no later feature phase begins.

Positive checks:

- Every active governing statement describes output duration as outcome-driven.
- Provider chunks and timeouts are described as internal safety controls.
- Gemini remains the only synthetic voice.

Negative checks:

- No active governing document still requires 20–60 seconds, exactly four beats, or an approximately 40-second narration.
- No document promises infinite source length or provider-native TTS word timestamps.

Evidence:

- Cross-document `rg` scan.
- Document diff review.
- Completed pre-build context record in `PROGRESS.md`.

Acceptance gate:

- The owner-approved baseline and all governing documents agree.

Rollback:

- Revert only the documentation commit or switch back to `main`; no runtime state exists.

### Phase B — Version the Timeline and Persistence Contracts

Purpose: remove timebase ambiguity before duration behavior changes.

Deliverables:

- One explicit candidate-relative provider timing contract.
- Deterministic local conversion: `source_time = version.source_start + candidate_time`.
- Versioned narration/manifest/failure schemas that remain able to read existing saved records.
- Measured fields for PCM duration, audible start/end, scheduled start/end, alignment result, and intentional-silence coverage.
- Migration/read-normalization tests for existing narration drafts and frame manifests.

Positive checks:

- A clip at source `2–52` with candidate beats `1–12` maps exactly to source `3–14`.
- Existing absolute-time records load through the legacy reader without mutation.
- A failed TTS timing gate records sanitized measured facts before correction.

Negative checks:

- Mixed, missing, or unknown timebase input is rejected.
- No numeric-range heuristic decides whether a timestamp is relative.
- Old artifacts are never rewritten merely because they are read.

Evidence:

- Focused model/service tests.
- Serialized fixture comparison.
- Diff contains no selection/narration behavior beyond the contract seam.

Acceptance gate:

- All timebase and backward-read tests pass before Phase C.

Rollback:

- Additive schema/read path only; pre-correction files remain valid and untouched.

### Phase C — Remove Final-Output Duration Gates

Purpose: allow selection, adjustment, and revision to preserve the complete useful interval.

Deliverables:

- Selection prompt asks Gemini for complete outcome-supported candidates without a duration quota.
- Long speech evidence is compacted or windowed with deterministic timestamp coverage rather than placing an arbitrarily large transcript into one opaque prompt.
- Local correction requires `0 <= start < end <= source_duration`, contiguity, and valid speech/visual boundaries.
- Review adjustments use the same source-contained policy.
- Editorial revision uses the same output policy.
- A duration decision record explains why the interval is complete for the saved goal.
- UI and error text stop describing 20–60 seconds as supported output.

Positive checks:

- Valid 5-second, 19-second, 65-second, 130-second, and 1,800-second deterministic candidates survive.
- Speech candidates still snap to real local words.
- Visual-only candidates retain validated Gemini timestamps.
- A full-source candidate is allowed.

Negative checks:

- Zero, negative, reversed, out-of-source, overlapping-invalid, or non-finite intervals fail.
- Boundary snapping cannot move a candidate outside the source.
- Local code cannot invent a fixed candidate when Gemini returns none.

Evidence:

- Selection/review/revision unit tests and API tests.
- Sanitized persisted candidate fixtures.

Acceptance gate:

- No active selection, review, or revision path contains a universal output-duration constant.

Rollback:

- Behavior isolated behind versioned validators; branch can return to the old contract without modifying sources or prior candidates.

### Phase D — Scale Visual Evidence and Editorial Context

Purpose: give Gemini complete ordered evidence for long outputs without one unbounded request.

Deliverables:

- A complete local visual manifest whose section count follows meaningful source changes and coverage needs.
- Bounded ordered manifest windows/pages, each with stable section IDs and overlap anchors.
- Bounded ordered transcript-evidence windows for speech-dense long sources, with complete source-time coverage and no invented summary.
- Local validation that windows collectively cover the candidate with no missing or reordered interval.
- Existing 120-second editorial context becomes a per-window maximum, not an output limit.
- Director aggregation contract that reconciles window-level observations into one candidate-level plan.

Positive checks:

- A greater-than-120-second fixture produces multiple ordered windows covering the entire candidate.
- Opening, closing, and visual changes remain represented.
- Reopening a project reconstructs identical manifest/window membership locally.

Negative checks:

- A missing, duplicated, reordered, mismatched-hash, or out-of-range window fails before Gemini.
- No request silently drops sections after the eighth.
- Provider context is not treated as durable memory.

Evidence:

- Manifest/window tests.
- Exact coverage calculation.
- Fake Gemini request inspection proving bounded payloads and complete aggregation.

Acceptance gate:

- Complete output coverage is proven independently of any one request's section or duration limit.

Rollback:

- New manifest version uses separate files; prior eight-section manifests remain readable.

### Phase E — Build Semantic Gemini Narration and Local Scheduling

Purpose: decouple voice quality and visual meaning from guessed fixed-duration beats.

Deliverables:

- Gemini director returns a variable ordered list of semantic speech and intentional-silence segments in candidate time.
- Every speech segment has exact spoken text and visual evidence; every silence segment has a visible reason.
- Gemini TTS synthesizes each speech segment with the selected existing built-in voice.
- Initial TTS request allowance equals the validated speech-segment count; any correction allowance is separately bounded and disclosed.
- Exact PCM duration and audible bounds are measured before scheduling.
- Existing local Faster Whisper aligns the generated audio for optional word-level captions without altering PCM.
- Deterministic scheduler places actual audio inside its evidence window and covers the candidate with speech or explicit silence.
- If audio cannot fit its evidence window, the active correction turn receives the exact measured conflict and returns a complete revised semantic plan; unchanged TTS results are reused.
- Final PCM is composed locally and cannot stretch the source video.

Positive checks:

- Variable segment counts work for short, 65-second, and greater-than-120-second fixtures.
- Actual PCM durations determine scheduled ends.
- Planned silence may exceed 1.25 seconds when it has a recorded visual reason.
- An unchanged semantic segment reuses cached Gemini PCM during correction.
- The final audio track has exactly the candidate duration.

Negative checks:

- Uncovered timeline intervals, overlapping scheduled speech, audio outside evidence, silent/empty PCM, text/audio alignment mismatch, and request-budget overflow fail safely.
- A failed alignment cannot fabricate word timings.
- The code cannot call another TTS provider or select an unapproved voice.
- A single long Gemini TTS request cannot replace semantic chunking.

Evidence:

- Fake director/TTS fixtures with variable PCM lengths.
- Sanitized failure records containing measured facts.
- WAV/PCM duration checks.
- Provider-call count assertions.

Acceptance gate:

- The reported 1.4-second case is reproduced as an explicitly classified schedule interval and no longer fails merely because it exceeds a global threshold.

Rollback:

- New narration draft version and separate artifacts; prior narration files and ledgers remain unchanged.

### Phase F — Adapt Captions, Quality Review, Rendering, and UI

Purpose: make downstream consumers use the scalable timeline without introducing a new editor.

Deliverables:

- Phrase captions use measured segment audio bounds.
- Word-sequence captions require validated local alignment.
- Caption modes remain Gemini-directed and source-supported.
- Scene-aware framing analysis runs as resumable scene/windows with cached results and the existing safe fallback instead of one opaque 4-fps pass over an arbitrarily long candidate.
- Quality-review frame selection pages across the complete draft while each one-review request stays bounded.
- Renderer consumes the complete candidate and composed audio generically.
- Long jobs expose durable unit progress and resume-safe state.
- UI explains selected duration, provider chunking, progress, intentional silence, alignment fallback, and review status in plain language.

Positive checks:

- Captions appear and disappear on measured audio boundaries.
- A long preview and approved output match candidate duration.
- Browser refresh reconstructs progress without restarting completed units.
- One visual review remains one critique and cannot regenerate.

Negative checks:

- No word-by-word treatment appears after failed alignment.
- The UI cannot imply a chunk is the complete video.
- Polling failure cannot duplicate provider or render work.
- No approval/export behavior is bypassed.

Evidence:

- ASS timing inspection.
- ffprobe duration/stream validation.
- API/static tests.
- Browser review at desktop and phone sizes using safe fixtures.

Acceptance gate:

- All downstream paths accept the versioned scalable timeline.

Rollback:

- New drafts and outputs are versioned; UI changes are branch-contained.

### Phase G — Scale Operational Safety Without Infinite Work

Purpose: prevent fixed whole-job deadlines from becoming hidden content-duration limits.

Deliverables:

- Inventory every subprocess and remote timeout against its work unit.
- Retain short per-unit probe/frame/pacing timeouts.
- Replace whole-output 900-second assumptions with documented work-scaled or chunk-resumable limits and hard safety ceilings.
- Treat selection transcript windows, framing scene/windows, frame extraction, TTS segments, caption assembly, and render/validation as named progress units where their cost scales with duration.
- Record heartbeat, current unit, completed/total units, failure category, and safe retry point.
- Preserve bounded provider polling, deletion attempts, correction turns, and browser backoff.

Positive checks:

- Simulated long work with healthy heartbeats can exceed the old whole-job deadline across multiple units.
- A stalled unit terminates and reports the exact retryable unit.
- Restart/retry skips valid completed units.

Negative checks:

- Infinite timeout, infinite retry, duplicate work, stale-heartbeat success, and orphaned temporary artifact cases fail.
- Safety ceilings cannot reject a candidate merely from its declared output duration.

Evidence:

- Clock-injected tests.
- Operation-state fixtures.
- Subprocess timeout assertions.

Acceptance gate:

- Every time limit is classified as retained per-unit safety or removed final-output policy.

Rollback:

- Operation records remain backward-readable; no running job is migrated in place.

### Phase H — Full Validation, Real Acceptance, and Release Review

Purpose: prove the exact candidate and preserve a clean recovery path.

Deliverables:

- Full automated suite and syntax checks.
- Repository-wide duration/cap/timeout scan reconciled against `TC-01` through `TC-31`.
- Deterministic 5-second, 19-second, 65-second, 130-second, and 1,800-second structural fixtures.
- Nonzero source-offset timebase regression.
- TTS alignment success/failure and phrase fallback tests.
- Long-job heartbeat/timeout tests.
- Owner-authorized real approximately 65-second Gemini selection/director/TTS/preview run.
- Human review of the real preview and explicit acceptance or rejection.
- Source hashes and prior artifact checks.
- Exact Git diff, dependency diff, secret/private-data scan, and rollback rehearsal.

Positive checks:

- Real 65-second video remains one continuous selected output and one complete Gemini-voiced draft.
- Preview duration, audio duration, caption coverage, and saved timeline agree.
- Source and prior artifacts retain their hashes.

Negative checks:

- Search active code/docs/tests for old 20–60, exactly-four, 9–11, 17–19, 1.25-gap, total-120-second-audio, total-eight-section, and fixed-eight-request behavior.
- Confirm the old global 90% narration-share rule, one-request full-transcript assumption, and one-pass full-candidate 4-fps framing workload no longer act as hidden long-output gates.
- Verify no new dependency/provider/service, secret, private runtime path, or source mutation.

Evidence:

- Exact commands/results in `PROGRESS.md`.
- Sanitized artifact metadata and ffprobe output.
- Owner acceptance recorded separately from test success.

Acceptance gate:

- Functionality, execution readiness, residual blockers, and owner acceptance are all reported separately.

Rollback:

- Before merge, demonstrate that `main` still points to `b627770` and that a clean worktree from that commit starts/tests independently.
- Do not delete runtime artifacts during rollback.
- Merge only after owner acceptance; otherwise retain or discard the feature branch without changing `main`.

## 6. Requirement Traceability

| Requirement | Baseline source | Implemented in | Positive test | Negative test | Acceptance evidence |
|---|---|---|---|---|---|
| No universal output timeframe | `OWN-01`, `TC-02`–`TC-08` | C, E, F | 5s/65s/130s candidates and drafts | zero/reversed/out-of-source | Persisted boundaries and ffprobe |
| Gemini remains the voice | `OWN-02`, `OC-02` | E | Gemini fake/real voice artifact | no alternate provider seam | Provider-call log and dependency diff |
| Explicit timebase | `RUN-02`, `TC-20` | B | source `2–52`, candidate `1–12` | missing/mixed timebase | Serialized schedule |
| Correctly explain/handle the 1.4s gap | `RUN-01`, `TC-21`, `TC-22` | B, E | explicit justified silence | uncovered interval | Measured failure/success record |
| Complete long visual evidence | `TC-09`, `TC-12` | D | multi-window 130s/1800s | missing/reordered page | Coverage proof |
| Honest word timing | `EXT-01`, `EXT-02`, `TC-19` | E, F | local alignment success | mismatch/no timing fabrication | ASS inspection |
| Long TTS quality | `EXT-01`, `TC-18` | E | semantic multi-chunk assembly | one giant long request | Provider-call assertions |
| No timeout-based hidden duration cap | `OWN-03`, `TC-13`–`TC-16` | G | healthy multi-unit long job | stalled/infinite retry | Clock-injected state tests |
| Preserve source/prior artifacts | Current scope and `OWN-05` | Every phase | hash equality/versioned output | overwrite/path escape | Hash and path audit |
| Safe revert | `OWN-05` | A, H | clean baseline worktree | runtime-data deletion prohibited | Git and startup evidence |

## 7. Plan Review

Review perspective: attack this plan using the owner request, `GB-DA-001-v0.2`, verified implementation evidence, and current Gemini requirements.

Findings:

- Premise risk: removing all timeouts would be unsafe and is not needed to remove output-duration limits. Resolved by separating output, request, and operation constraints.
- Feasibility risk: Gemini TTS does not document generated-word timestamps. Resolved by preserving Gemini PCM and using existing local alignment only for timing.
- Quality risk: one very long TTS call may drift. Resolved through semantic chunking and local composition.
- Completeness risk: eight screenshots cannot cover arbitrary durations. Resolved through a complete local manifest plus bounded windows.
- Hidden-capacity risk: long outputs require more transcript evidence, framing samples, frames, segments, provider calls, storage, and render time. Resolved through named bounded work units, durable progress, and reuse rather than removing safety.
- Correction-loop risk: fixed eight calls does not scale, while unlimited calls are unsafe. Resolved by a disclosed segment-derived initial allowance and separately bounded correction allowance.
- Migration risk: changing persisted models could invalidate saved projects. Phase B is isolated and must pass backward-read tests before behavior changes.
- Test-cost risk: real 30-minute Gemini/TTS acceptance would be expensive. The plan requires deterministic maximum-duration proof and leaves greater real-provider testing to owner authorization.
- Scope risk: a general timeline editor, provider change, or background worker is unnecessary. All remain prohibited.
- Rollback risk: Git rollback does not remove untracked runtime media. The plan treats code rollback and artifact preservation separately.

Plan-quality result: **Internally coherent and fully traced.**

Execution-readiness result: **Phase A authorized; runtime implementation waits for governing-document propagation and build entry.**

Owner-acceptance result: **Approved 2026-07-28.**

## 8. Plan Change Control

Any material change must:

1. Identify whether it is verification, correction, or new design.
2. Update the approved grounding source first when it changes an owner decision, requirement, risk, dependency, or acceptance condition.
3. Freeze a new plan candidate identity.
4. Repeat the separated plan review.
5. Record owner acceptance independently from plan quality and execution readiness.

## 9. Mandatory Phase 03 Build Prompt

Authoritative source: owner-supplied `PHASE-03-BUILD-PROMPT.md`

The following build prompt applies in full to every implementation action governed by this document:

> Before creating, generating, modifying, refactoring, or deleting code or another implementation artifact, re-ground on the original owner instruction, governing baseline, locked decisions, active phase, and open blockers, then state the exact success scenario, permitted scope, planned or affected components and interfaces, and acceptance evidence for this build step. Freeze a build contract that separates required behavior, invariants, applicable external requirements, allowed implementation discretion, labeled assumptions, unresolved unknowns, positive and negative tests, and rollback or reversal. Resolve material ambiguity through the proper owner or authority, and use the narrowest reversible choice for nonmaterial implementation details while recording its reasoning. Implement the smallest complete vertical addition or change in dependency order, preserving controlled contracts, data and security boundaries, current-phase scope, and unrelated user work, while recording adjacent improvements as separate proposals. Keep tests anchored to approved behavior, run boundary, failure, and regression cases, and compare the complete implementation diff and dependency changes with the frozen build contract before continuing. Freeze a versioned candidate artifact and review it from the original requirements and governing baseline using a perspective separated from coding, classifying findings as implementation defects, approved corrections, or new design requiring owner authorization. Propagate authorized changes through code, tests, migrations, configuration, generated artifacts, documentation, evidence, and rollback, build and verify the exact candidate in its intended environment, and report functionality, execution readiness, residual blockers, and owner acceptance separately.
