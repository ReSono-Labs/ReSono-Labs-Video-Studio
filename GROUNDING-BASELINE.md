# Grounding Baseline — Duration-Agnostic Gemini Workflow

Candidate identity: `GB-DA-001-v0.2`

Candidate frozen: 2026-07-28

Acceptance status: **Owner approved**

Current readiness: Phase DA-A governing-document propagation and the DA-B build-entry recheck passed on 2026-07-28. Phase DA-B runtime contract work is authorized.

Rollback baseline: Git commit `b627770` on `main` (`Fix transcription timestamp handling`)

Working branch: `duration-agnostic-gemini-plan`

## 1. Authority and Change Control

Until this candidate is approved and propagated, the current repository authority remains:

1. The owner's explicit written instructions.
2. `AGENTS.md`.
3. `SCOPE.md`.
4. `BUILD_PLAN.md`.
5. `TECHNICAL_SPEC.md`.
6. `EDITORIAL_PHASE_TWO.md`.
7. `ACCEPTANCE.md`.
8. `PROGRESS.md`.
9. Verified implementation and runtime evidence.
10. Applicable current external requirements.
11. Labeled assumptions and hypotheses.

After owner approval, this baseline must be added as the first mandatory project read in `AGENTS.md`. Its approved decisions must then be propagated to `SCOPE.md` first and to every dependent governing document before application code changes.

This document is the authoritative location for the correction's objective, terminology, owner decisions, verified constraint inventory, smallest scope, failure criteria, unknowns, and acceptance interpretation. The implementation plan owns sequencing. The build contract owns component-level behavior and tests. Existing governing documents continue to own all unaffected product behavior.

## 2. Source and Provenance Register

| ID | Source | Authority/classification | Material contribution | Revalidation |
|---|---|---|---|---|
| `OWN-01` | Owner instruction: the workflow must not be bound to a 40-second or other universal output timeframe | Owner constraint | Output duration must follow the requested outcome and usable source material | Owner approval of this candidate |
| `OWN-02` | Owner instruction: retain Gemini voice generation; do not replace it with another voice model/provider merely to obtain timestamps | Owner decision | Gemini remains the only synthetic voice producer in this correction | Owner approval of this candidate |
| `OWN-03` | Owner instruction: fully review the project for every limited-timeframe dependency | Owner constraint | The audit must cover code, schemas, prompts, tests, documentation, provider limits, and operational timeouts | Review this document's Section 8 |
| `OWN-04` | Owner instruction: use the drift-protection Phase 00, 01, and 03 prompts to structure the correction | Owner decision | A grounding baseline, traceable plan, and frozen build contract are required before code | Verify the three candidate documents exist and cross-reference one another |
| `OWN-05` | Owner instruction: an existing Git commit and GitHub repository must provide a safe revert path if the correction fails | Owner constraint | Work must remain isolated and reversible | Compare the working branch with `b627770`; do not rewrite `main` |
| `REP-01` | Current governing documents, read completely in the mandatory order on 2026-07-28 | Verified project evidence | Current product boundaries, sequential gates, privacy rules, dependencies, and acceptance obligations | Reread before implementation and at every phase gate |
| `REP-02` | Current source and tests, audited on 2026-07-28 | Verified project evidence | Exact duration, timing, count, timeout, and persistence constraints listed in Section 8 | Repeat repository-wide scans after every implementation phase |
| `RUN-01` | Saved failed narration correction record under ignored local `work/` data | Verified runtime evidence | The reported 1.4-second gap is a scheduled gap between a segment's measured PCM end and the next segment's start, not a text-to-speech handoff delay | Reproduce with a sanitized deterministic fixture |
| `RUN-02` | Current narration time canonicalization | Verified implementation defect | Valid absolute source times can be mistaken for candidate-relative times when every value is numerically less than clip duration | Add a regression fixture with source range `2–52` and absolute beats inside that range |
| `EXT-01` | [Official Gemini TTS guide](https://ai.google.dev/gemini-api/docs/speech-generation), last revalidated 2026-07-28 | Applicable external requirement | Gemini TTS accepts text and returns audio; its documented response does not provide TTS word timestamps; output quality may drift beyond a few minutes; Google recommends smaller transcript chunks; the TTS context window is 32k tokens | Revalidate immediately before implementation and before release |
| `EXT-02` | [Official Gemini Interactions API reference](https://ai.google.dev/api/interactions-api), last revalidated 2026-07-28 | Applicable external requirement | Word timestamp granularity belongs to speech-recognition/transcription configuration; it is not documented as timing metadata for generated TTS audio | Revalidate immediately before implementation and before release |
| `DP-00` | Drift-protection Phase 00 prompt | Applicable owner-selected process requirement | Freeze and obtain approval for this baseline before material design/build work | Candidate identity and acceptance status check |
| `DP-01` | Drift-protection Phase 01 prompt | Applicable owner-selected process requirement | Trace every requirement through plan, tests, evidence, and acceptance | Plan traceability review |
| `DP-03` | Drift-protection Phase 03 prompt | Applicable owner-selected process requirement | Freeze the build contract, review the diff against it, and preserve rollback | Build-entry and build-exit checks |

No private source filename, API key, provider interaction ID, prompt payload, or private runtime artifact is authority for the public plan.

## 3. Controlled Terms

These meanings control the correction:

- **Source duration**: the duration of the preserved uploaded source. The existing accepted range is greater than zero and no more than 1,800 seconds.
- **Output duration**: the duration of a selected or revised video. This correction proposes no universal minimum or maximum other than being a positive contiguous interval inside the source.
- **Duration-agnostic**: output eligibility and narration structure do not depend on fixed 20–60-second, four-beat, 40-second, 120-second, or eight-section assumptions. It does not mean infinite input, infinite provider requests, infinite retries, or unbounded subprocesses.
- **Provider chunk**: one bounded Gemini request used as part of a larger output. A chunk limit protects quality, cost, and provider compatibility; it must not truncate or reject the complete output.
- **Operation timeout**: a local or remote safety limit for one unit of work. It must scale with known work or apply per resumable unit; it is not an output-duration rule.
- **Source time**: an absolute timestamp in the preserved original.
- **Candidate time**: a zero-based timestamp inside the selected output.
- **Audio time**: a zero-based timestamp inside generated PCM or the composed narration track.
- **Visual section**: one locally derived, contiguous region of the candidate timeline with one or more real source-frame anchors.
- **Narration segment**: one semantic spoken unit mapped to visual evidence. Its count and duration follow content, not a fixed quota.
- **Intentional silence**: an explicit, visually justified interval in the timeline record.
- **Unplanned gap**: an uncovered interval caused by scheduling, timebase, synthesis, or persistence error.
- **PCM duration**: exact decoded duration calculated from byte count, sample rate, channel count, and sample width.
- **Audible interval**: the measured non-silent portion of generated PCM. It is distinct from the full PCM buffer.
- **Alignment**: mapping the exact generated spoken text to the already-generated Gemini audio. The existing local Faster Whisper dependency may be proposed for this measurement; it does not synthesize, replace, restyle, or alter Gemini's voice.

## 4. Objective and Public Promise

### Objective

Allow the existing local application to select, revise, narrate, caption, review, and export a complete source-supported video of any valid duration within its source, without silently forcing the result into a 20–60-second or approximately 40-second treatment.

### Proposed public promise

The application chooses duration from the saved goal, destination, complete source thought or visual sequence, and user direction. It may preserve the entire source when that is the requested outcome. Gemini remains the narration voice. Local code measures, validates, aligns, schedules, captions, renders, and preserves every artifact.

### Observable success

The correction is successful only when all of the following are true:

1. A valid sub-20-second source can pass selection, review, narration, and preview when its complete useful content is shorter than 20 seconds.
2. The owner's approximately 65-second continuous-video case can remain one candidate and produce one reviewable Gemini-voiced draft without a 60-second rejection or four-beat coercion.
3. A deterministic greater-than-120-second fixture proves selection, revision, manifest pagination, narration scheduling, persistence, captions, and rendering are not capped by the old 120-second or eight-section schemas.
4. A deterministic maximum-supported-source fixture proves planning and job state scale to 1,800 seconds without allocating one giant provider request or truncating the output.
5. Every provider-returned time uses one declared timebase. A source beginning at a nonzero timestamp cannot be shifted by a heuristic.
6. Generated audio duration and audible bounds are recorded before scheduling decisions. Failure records preserve the actual values needed to reproduce a gate failure.
7. Intentional silence is represented explicitly; an unplanned gap is rejected because it is uncovered, not merely because it exceeds an arbitrary global number of seconds.
8. Exact word-sequence captions are used only when local alignment of the generated Gemini audio passes validation. A failure cannot fabricate timing; it must use a truthful phrase-level fallback or stop that caption treatment.
9. Long narration is assembled from bounded semantic Gemini TTS chunks, as required for provider quality, while the final output remains continuous and duration-agnostic.
10. A healthy long-running job is not failed merely because a fixed 900-second whole-operation timeout elapsed; each bounded unit remains cancellable, retryable, and visible through durable progress.
11. All prior source-preservation, privacy, one-operation, review, approval, and versioning guarantees continue to pass.
12. Reverting to `b627770` restores the pre-correction tracked tree without deleting user source files or prior generated artifacts.

## 5. Smallest Approved Scope Candidate

The following is the smallest complete correction proposed for owner approval:

- Remove universal 20–60-second eligibility from selection, manual boundary review, and editorial revision.
- Make candidate duration an explicit outcome-driven Gemini decision that local code validates only for positive, source-contained, contiguous boundaries and complete speech/visual boundaries.
- Replace every ambiguous narration timestamp with one declared candidate-relative timebase and deterministic local conversion to source time.
- Replace the exactly-four 9–11-second narration contract with a variable semantic segment plan covering the selected visual sequence.
- Keep Gemini as the only synthetic voice generator.
- Generate Gemini speech in bounded semantic chunks, measure exact PCM and audible intervals, and compose the complete track locally.
- Use the already-approved local Faster Whisper dependency only to align generated words for optional word-level caption choreography. It cannot change the audio.
- Represent both spoken and intentional-silence intervals explicitly and reject only uncovered or invalid timeline regions.
- Replace a single global eight-section manifest with bounded windows/pages whose combined local manifest covers the entire candidate.
- Replace fixed narration schema limits that cap total script, audio, beats, sections, usage records, or saved drafts with scalable validated storage and per-request safety limits.
- Separate provider/request capacity limits from final output duration.
- Convert fixed whole-job timeouts into per-unit or work-scaled safety limits with durable progress.
- Update affected tests, README limitations, governing documents, and `PROGRESS.md`.
- Run deterministic short, 65-second, greater-than-120-second, nonzero-source-offset, alignment-failure, long-job, and rollback checks; run a real owner-authorized Gemini/TTS 65-second acceptance after local tests pass.

## 6. Explicitly Deferred or Prohibited

This correction does not authorize:

- ElevenLabs or any other replacement TTS provider.
- A new speech synthesis model, voice-cloning system, music generator, or audio-effects service.
- Removal of the existing 30-minute source-intake maximum.
- Infinite retries, infinite Gemini continuation sessions, infinite provider uploads, or subprocesses without safety termination.
- A general-purpose timeline editor, new frontend framework, database, queue service, worker process, Docker, account system, publishing integration, analytics, MCP, or cloud storage.
- Changing the selected Gemini built-in voice merely because another service exposes timing metadata.
- Claiming Gemini TTS supplies word timestamps when its current official TTS contract does not document them.
- Altering or overwriting a source, prior candidate, prior narration draft, or prior export.
- Implementing unrelated deferred UI or product work.

## 7. Responsibility and Decision Boundaries

| Concern | Accountable authority | Responsibility |
|---|---|---|
| Product objective, acceptable output-duration meaning, source maximum, and whether existing local alignment is acceptable | Owner | Approve or reject this baseline candidate |
| Gemini TTS capabilities and limitations | Google official documentation | Define current provider behavior; revalidate before build/release |
| Semantic content and source-supported narration plan | Gemini director under strict JSON schema | Propose only; never execute local work |
| Boundaries, timebase conversion, duration measurement, alignment validation, scheduling, captions, rendering, artifact persistence, and failure handling | Local application | Deterministic execution and validation |
| Final quality and export approval | Owner | Human review and explicit approval |
| Scope and phase gates | Approved governing documents | Control implementation order |
| Build evidence and rollback proof | Implementing agent | Record exact commands, results, diff, and recovery point |

Available capacity remains one Python application process, one local web page, local JSON files, one analysis/render operation at a time, current approved dependencies, FFmpeg/ffprobe, and explicit user-triggered Gemini calls. No monetary budget or maximum external-call spend has been supplied. Therefore real-provider acceptance must remain an explicit owner-triggered gate and cost cannot be assumed unlimited.

## 8. Complete Timeframe and Scaling Constraint Inventory

This table is the authoritative audit. “Remove” means remove as a final-output eligibility rule. “Retain/adapt” means preserve a bounded internal safety mechanism without limiting final output duration.

| ID | Current location and constraint | Classification | Consequence | Required treatment |
|---|---|---|---|---|
| `TC-01` | `media.py`: source must be `>0` and `<=1800s` | Owner-approved product boundary | Limits source duration, not the 40-second draft | Retain unless the owner separately expands source scope |
| `TC-02` | `select.py`: `MIN_CLIP_SECONDS=20`, `MAX_CLIP_SECONDS=60`; prompt and correction enforce both | Final-output duration bind | Rejects complete short or long outcomes before review | Remove universal bounds; validate positive, source-contained, contiguous, outcome-supported boundaries |
| `TC-03` | `review.py`: adjusted boundaries must remain 20–60 seconds | Final-output duration bind | User cannot restore a full 65-second selection | Remove universal bounds; preserve source and ordering validation |
| `TC-04` | `revise.py`: revised range must remain 20–60 seconds | Final-output duration bind | Editorial correction cannot preserve or create longer complete outputs | Remove universal bounds; preserve bounded-context and evidence validation through windowing |
| `TC-05` | `narration.py`: exactly four beats, each 9–11 seconds and 17–19 words | Structural duration bind | Makes valid narration feasible mainly around 36–44 spoken seconds and strongly biases drafts toward 40 seconds | Replace with variable semantic narration segments |
| `TC-06` | `narration.py`: opening within 1s, closing within 2s, every planned and measured gap `<=1.25s` | Global pacing bind | Treats natural or visually meaningful pauses as failures and conflates buffer end with audible speech | Replace with explicit speech/silence timeline coverage and measured audible bounds |
| `TC-07` | `narration.py`: global 600-character script, 120-word maximum, minimum about `1.4 words × clip seconds` | Total narration bind | Rejects long scripts and forces excessive speech density across quiet visual sequences | Apply provider-safe limits per semantic chunk; validate total plan structurally rather than by one fixed total |
| `TC-08` | `models.py`: beat audio `<=30s`, complete draft audio `<=120s`, estimated words `<=200` | Schema duration bind | Valid longer drafts cannot be persisted even if synthesis/rendering succeeds | Replace total caps with safe numeric validation; keep any provider limit at chunk level |
| `TC-09` | `frame_manifest.py` and `models.py`: maximum eight sections; coverage fill stops at eight; target gap `<=8s`; minimum section 3s | Visual-context scaling bind | Longer outputs receive sparse evidence and cannot represent all meaningful changes | Store an unbounded-by-duration local manifest with bounded request windows/pages |
| `TC-10` | `models.py`: narration beat section IDs, plan beats, TTS usage records, rendered review frames, and saved drafts use maxima of six or eight | Capacity bind correlated with duration/retries | Longer plans or legitimate retained versions fail model validation | Replace total-history/total-plan caps where they limit duration; keep bounded per-request payloads and retention policy only with owner approval |
| `TC-11` | `narration.py`: maximum eight TTS requests per draft | Provider-call bind correlated with segment count | Variable or long narration cannot be synthesized | Scale initial budget to the validated segment count plus a separately bounded correction allowance; disclose it before the call |
| `TC-12` | `editorial.py`: one bounded context proxy is limited to 120 seconds | Provider-context bind | A longer output cannot be fully reviewed in one request | Retain 120 seconds as a per-window privacy/cost limit; cover long outputs with ordered overlapping windows and local aggregation |
| `TC-13` | `select.py`: remote processing 300s, analysis proxy 900s, two deletion attempts, 2s polling | Operational safety | A slow provider/upload can fail independent of content quality | Retain bounded polling/deletion; make timeout work-aware where source size materially affects it; never turn it into output eligibility |
| `TC-14` | `transcribe.py` and `render.py`: FFmpeg/transcription/render timeout 900s | Whole-operation safety that may scale poorly | A valid long source/output can be killed while making healthy progress | Split resumable units where possible or calculate a documented duration-aware timeout with a hard safety ceiling and progress heartbeat |
| `TC-15` | frame extraction/quality 90s, media probe 20s, local `atempo` 30s | Per-unit operational safety | Normally independent of final duration, but failures must identify the unit | Retain as per-unit safety limits; test and document them |
| `TC-16` | browser polling 2s with bounded backoff to 10s | Observation interval, not content duration | Does not limit output; protects responsiveness | Retain |
| `TC-17` | caption grouping uses seven-word phrases and 0.4s pauses | Readability/timing behavior | Does not cap output, but may affect long caption density | Retain unless segment/caption tests show a correctness conflict |
| `TC-18` | Gemini TTS official 32k-token context and quality drift beyond a few minutes | Applicable provider requirement | One giant TTS request is unsafe even when final output is long | Split speech by semantic segment; compose locally; revalidate provider documentation |
| `TC-19` | Gemini TTS returns audio without documented TTS word timestamps | Applicable provider capability boundary | Local code cannot honestly use provider-native word timing | Measure PCM and use validated local alignment for word choreography; otherwise use truthful phrase timing |
| `TC-20` | `_canonicalize_timed_evidence` guesses relative versus absolute time from numeric range | Verified timebase defect | Absolute `3–14s` for a source clip `2–52s` can be shifted to `5–16s`, causing a false opening failure | Remove inference; require an explicit provider timebase and deterministic conversion |
| `TC-21` | `_validate_actual_audio_flow` compares next planned start with prior full PCM-buffer end | Verified measurement defect | The “1.4-second gap” is a computed scheduled gap, not a gap between displayed text and audible speech | Persist full PCM and audible bounds, then validate explicit scheduled coverage |
| `TC-22` | Failed correction records retain plans but show `actual_audio_duration_seconds: null` | Evidence defect | The exact synthesized durations behind a failure cannot be reconstructed | Persist sanitized measured durations/audible bounds before correction or failure recording |
| `TC-23` | Rendering and FFmpeg filter construction use candidate start/end generically | Verified scalable component | The core renderer is not inherently tied to 40 seconds | Preserve; add long-duration regressions rather than rewrite |
| `TC-24` | README, Gemini/TTS guide, `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `ACCEPTANCE.md` state 20–60/four-beat limits | Governing/public contract bind | Code-only removal would leave contradictory authority and false public documentation | Update governing source first, then all dependent documents and tests |
| `TC-25` | `select.py`: 3-second boundary-extension and 0.3-second speech-silence heuristics | Local boundary heuristics, not output limits | These may move an endpoint but do not reject a duration by themselves | Retain only as evidence-tested word-boundary heuristics; classify them explicitly in tests/docs |
| `TC-26` | `narration.py`: 90% narration-share rule, 0.75-second pacing tolerance, 0.82–1.18 local tempo range, 0.15-second slot reserve, and two planning corrections | Mixed global pacing and bounded quality/retry controls | The share rule can impose global density; the other values protect per-segment naturalness/cost | Remove global density as eligibility; retain/revalidate bounded per-segment tempo and correction safety |
| `TC-27` | `config.py`: default 2 GiB upload maximum and 10-second FFmpeg/ffprobe startup checks | Capacity and startup safety, not direct output limits | High-bitrate long sources may reach the byte cap before the 30-minute cap | Retain as explicit intake capacity unless the owner separately changes it; never describe it as an output-duration rule |
| `TC-28` | `reframe.py`: scene detection and face sampling at 4 fps across the complete candidate | Linear workload scaling risk | A 30-minute full candidate can require thousands of samples even though no explicit duration validator rejects it | Process framing in resumable scene/windows with progress, reuse, and the existing safe fallback; do not sample an unbounded candidate as one opaque unit |
| `TC-29` | `select.py`: the full word-timestamp transcript is currently placed in one Gemini selection prompt | Provider-context scaling risk | A long speech-dense source can exceed practical request context even when video duration is accepted | Page or compact transcript evidence with deterministic coverage while keeping one source-level selection decision |
| `TC-30` | `models.py`: evidence, findings, notes, versions, queue items, and other list caps of 20/50/100 | General persistence/payload capacity | Most are unrelated safeguards, but total narration evidence or complete long-output review evidence can become duration-correlated | Audit each cap by ownership; keep bounded per-request lists, remove/partition only total-output lists that truncate required evidence |
| `TC-31` | `captions.py`: when aligned words are unavailable, phrase position and word-sequence events are guessed by dividing the planned segment evenly by script-token position | Timing-correctness defect | Captions can appear confidently word-synchronized without measured speech timing | Prohibit guessed word-sequence timing; use validated aligned words or a plainly phrase-level event bounded by measured segment audio |

## 9. Dependencies

The correction must proceed in this order:

1. Owner confirms or corrects this baseline.
2. Approved decisions are propagated to `SCOPE.md`, then dependent governing documents.
3. The timebase and persisted contract are versioned before behavior changes.
4. Selection/review/revision duration policy is corrected.
5. Complete visual-context windowing is implemented.
6. Semantic narration planning, Gemini TTS chunking, measurement, alignment, and scheduling are implemented.
7. Captions, quality review, rendering, operational timeouts, and UI are adapted.
8. Deterministic tests pass.
9. The owner authorizes the real Gemini/TTS 65-second acceptance run.
10. The complete diff, artifacts, public documentation, and rollback are reviewed before merge.

No later step may be used to hide an earlier contract failure.

## 10. Risk, Failure, and Stop Conditions

Stop the build and return to the owner when:

- “No timeframe” is interpreted differently from the recommended interpretation in Section 11.
- A proposed fix requires a new dependency, TTS provider, model, service, schema migration that discards prior records, or expansion beyond the current one-process design.
- Official Gemini TTS documentation changes materially before implementation.
- A long output can be created only by weakening source evidence, timebase validation, source preservation, or human approval.
- A provider/request chunk limit would truncate the requested final output rather than partition it.
- Exact word alignment cannot be validated and the requested presentation requires word-by-word captions with no acceptable fallback.
- The real 65-second acceptance would incur an external call the owner has not explicitly triggered.
- The baseline commit cannot be checked out in a separate safe worktree or prior artifacts cannot be preserved.
- Tests reveal that current persisted projects cannot be read safely after the proposed schema change.

The correction fails acceptance if any old universal duration gate remains in an active selection, review, revision, narration, caption, quality, render, UI, model, test, or public-document path; if the 65-second case is truncated; if another voice provider is used; if a timestamp is guessed; if failure evidence omits measured audio facts; or if rollback requires deleting user data.

## 11. Material Interpretations Requiring Owner Confirmation

| ID | Recommended interpretation | Why it is material | Current status |
|---|---|---|---|
| `OC-01` | “Not bound to any timeframe” means no universal output minimum or maximum inside the already-approved positive, at-most-30-minute source boundary. | Removing the 30-minute source maximum would be a separate capacity and scope expansion. | Approved 2026-07-28 |
| `OC-02` | Gemini remains the only synthetic voice. Existing local Faster Whisper may analyze the completed Gemini PCM solely to map words to time; it cannot change how the voice sounds. | This resolves word-caption timing without replacing Gemini or adding a dependency. | Approved 2026-07-28 |
| `OC-03` | Intentional visual pauses are allowed when explicitly represented; continuous talking from first frame to last is not required. Unplanned timeline holes remain errors. | A universal 1.25-second rule is the cause of the reported false failure. | Approved 2026-07-28 |
| `OC-04` | Bounded provider chunks and per-unit safety timeouts remain required. They may never become final-output duration limits. | Truly infinite calls/processes would be unsafe and conflict with current architecture. | Approved 2026-07-28 |
| `OC-05` | The real acceptance target is the owner's approximately 65-second continuous source; greater-than-120-second and 30-minute behavior may be proven deterministically unless the owner separately authorizes costly real-provider tests. | This controls external cost and test evidence. | Approved 2026-07-28 |

## 12. Candidate Review

Review perspective: compare the candidate with the original owner instructions, current repository evidence, and official Gemini requirements rather than with the proposed implementation.

Findings and dispositions:

- Unsupported inference risk resolved by approved `OC-01`: “unbounded” removes universal output-duration rules only; the 30-minute source maximum remains.
- Provider overreach risk: Gemini TTS is not claimed to return word timestamps. `EXT-02` distinguishes ASR timestamps from TTS output.
- Voice-quality risk: no replacement TTS is authorized. Existing transcription is proposed only as post-generation measurement in `OC-02`.
- Hidden-capacity risk: long outputs require more transcript evidence, framing samples, frames, segments, provider calls, storage, and render time. The plan must window named work units and scale budgets visibly rather than remove safety.
- Future-scope risk: no new provider, framework, service, editor, publishing, or infrastructure enters this correction.
- Contradiction risk: the committed runtime and truthful historical records still describe 20–60/four-beat behavior while the approved target does not. Governing/public target propagation starts at `SCOPE.md`; runtime replacement and acceptance follow in the documented phases.
- Failure-evidence risk: current correction records omit actual audio duration. `TC-22` makes persistence part of the correction.
- Rollback risk: the plan is isolated on a branch from `b627770`, and runtime data is not part of Git rollback. Migration must remain additive/read-compatible.

Candidate result: coherent and owner-approved. Phase A governing-document propagation is authorized; runtime implementation remains blocked until that gate and the build-entry recheck pass.

## 13. Approval Record

Owner response: “make sure the build prompt is in every document” followed by “once you do that you can start.”

Approved candidate identity: `GB-DA-001-v0.2`.

Approved at: 2026-07-28.

Authorized corrections: `OC-01` through `OC-05` and the dependency-ordered implementation plan, with the complete Phase 03 build prompt embedded in every planning document.

Rejected or modified interpretations: None.

Next permitted action after approval: update the governing documents in dependency order and freeze the corresponding build-entry candidate before changing runtime code.

## 14. Mandatory Phase 03 Build Prompt

Authoritative source: owner-supplied `PHASE-03-BUILD-PROMPT.md`

The following build prompt applies in full to every implementation action governed by this document:

> Before creating, generating, modifying, refactoring, or deleting code or another implementation artifact, re-ground on the original owner instruction, governing baseline, locked decisions, active phase, and open blockers, then state the exact success scenario, permitted scope, planned or affected components and interfaces, and acceptance evidence for this build step. Freeze a build contract that separates required behavior, invariants, applicable external requirements, allowed implementation discretion, labeled assumptions, unresolved unknowns, positive and negative tests, and rollback or reversal. Resolve material ambiguity through the proper owner or authority, and use the narrowest reversible choice for nonmaterial implementation details while recording its reasoning. Implement the smallest complete vertical addition or change in dependency order, preserving controlled contracts, data and security boundaries, current-phase scope, and unrelated user work, while recording adjacent improvements as separate proposals. Keep tests anchored to approved behavior, run boundary, failure, and regression cases, and compare the complete implementation diff and dependency changes with the frozen build contract before continuing. Freeze a versioned candidate artifact and review it from the original requirements and governing baseline using a perspective separated from coding, classifying findings as implementation defects, approved corrections, or new design requiring owner authorization. Propagate authorized changes through code, tests, migrations, configuration, generated artifacts, documentation, evidence, and rollback, build and verify the exact candidate in its intended environment, and report functionality, execution readiness, residual blockers, and owner acceptance separately.
