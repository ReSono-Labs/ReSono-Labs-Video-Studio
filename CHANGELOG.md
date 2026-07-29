# Changelog

This file records user-visible changes to ReSono Labs Video Studio. Runtime projects, uploaded sources, generated media, API keys, and local environment files are never part of a release.

## 2026-07-28 — Compact project management

- Added a compact per-project menu for renaming a local project or deleting it after confirmation.
- Project rename preserves the original source filename and media bytes.
- Project deletion removes only the selected project's local work and output directories and is blocked while processing is active.

## 2026-07-28 — Review recovery and local finished-output access

- Added `Resolve with Gemini` to failed result cards so a saved failed plan can be corrected from `Review & export` with its original brief, exact failure, rejected plan, and bounded source-video context.
- Added refresh-safe recovery milestones for Gemini resolution, validation, narration generation, and local rendering.
- Made the failed-draft recovery action large and visually prominent.
- Replaced the understated finished-video download link with a large `Open finished video folder` action because approved exports already live locally.
- The folder action derives only the current project's configured output directory, accepts no browser-supplied path, and performs no upload, publishing, media mutation, or re-render.

## 2026-07-28 — Duration-agnostic Gemini video workflow

### Output duration and continuity

- Removed the universal 20–60-second selected-clip and revision rules.
- Removed the approximately 40-second narration treatment and its fixed four-beat structure.
- A selected or revised output may now be any finite positive contiguous interval inside the preserved source. Gemini proposes source-supported boundaries from the saved user goal; local code validates them without inventing a preferred duration.
- A saved instruction for one continuous output is controlling for that project. It does not force other projects to use one candidate, the full source, or the same boundaries.
- Long outputs remain one continuous rendered video. Bounded provider requests and internal work windows do not cut the final output into separate files.
- Source intake still accepts positive-duration videos up to the approved 30-minute maximum.

### Gemini video grounding

- Narration planning now reviews bounded direct-video evidence instead of trusting AI-written screenshot summaries as factual proof.
- Candidates up to one video-context window are planned directly from that video. Longer candidates use ordered overlapping windows whose validated union covers the requested context.
- Added a second direct-video factual review before TTS. Every speech claim must be supported at its assigned visual time; broad, inferred, unsupported, or mistimed claims fail before rendering.
- Bound Gemini responses to the exact local source hash, candidate/version identity, context window, section IDs, ranges, and beat indexes. Independent local validation remains mandatory.
- Temporary Gemini files are requested for deletion after each bounded use. Local project JSON and revision records remain the durable source of truth.

### Narration, audio, and captions

- Replaced exactly four narration beats with a variable ordered sequence of semantic speech and explicit intentional-silence intervals.
- Retained Gemini as the only synthetic voice provider. No alternate TTS provider, voice clone, uploaded voice, or generated music was added.
- Speech is generated in bounded semantic work units, then composed into one candidate-length audio track.
- Exact decoded PCM duration and audible bounds are measured locally. The application does not stretch Gemini’s voice to fill the video.
- When measured narration ends before the next visual boundary, the caption ends with the measured speech and the remaining verified visual interval becomes explicit caption-free quiet.
- Added a second complete timeline validation after measured scheduling. The accepted timeline must remain ordered, contiguous, source-contained, and mapped to complete visual evidence.
- Exact word choreography is used only when generated-speech alignment is locally validated. Otherwise the application truthfully renders measured phrase captions.

### Request changes and revision workflow

- `Request changes` still opens bounded timestamped feedback tools and does not trigger AI merely by opening the panel or saving a note.
- Added `Create revised narrated draft` for feedback about generated narration or on-screen text. It creates a new narration draft from fresh bounded video evidence while preserving the prior draft.
- Kept visual-only source revision separate. `Create revised visual draft` uses the existing constrained editorial plan and local FFmpeg execution path.
- Generic editorial responses are now schema-bound to the exact source hash, candidate, version, and context selection before local validation.
- Gemini corrections no longer depend on a previous provider interaction or a deleted temporary file. Each correction receives the rejected structured plan and exact deterministic failure from durable local state, then undergoes fresh video verification.
- Earlier drafts, notes, correction records, previews, and the original source remain immutable review history.

### Long-work safety and persistence

- Replaced fixed whole-job media deadlines with duration-scaled safety limits and explicit hard ceilings.
- Framing work runs in observable bounded windows with progress, cooperative cancellation boundaries, and safe fallback behavior.
- Long transcripts, visual manifests, editorial context, narration evidence, and quality-review evidence use bounded ordered windows or deterministic compaction instead of silently omitting later content.
- Removed duration-correlated total-plan and artifact caps that prevented otherwise valid longer outputs from being persisted.
- Rendering remains atomic: temporary outputs are validated for streams, dimensions, codecs, and expected duration before publication.

### Product wording and controls

- Retained `ReSono Labs Video Studio` as the approved product name.
- Removed active social-video, short-video, estate-sale, and inventory defaults from AI role prompts and user-input examples. Social video remains one possible outcome rather than the assumed product identity.
- Updated disclosure text to distinguish bounded provider work units from final output duration.

### Validation

- A live 65.278-second source completed as one continuous Gemini-narrated and captioned review preview without being rejected at 60 seconds or divided into 40-second files.
- The accepted live plan contains six measured speech intervals and six explicit quiet tails covering the complete candidate.
- Direct-video verification accepted every final narration claim against the actual visible workflow.
- The accepted preview is 65.284 seconds with H.264 video and AAC audio; the preserved source hash remained unchanged.
- 150 deterministic tests pass. JavaScript syntax and Git diff-integrity checks pass.

### Remaining boundaries

- Source input is limited to 30 minutes under the current approved product scope.
- Provider video windows, image payloads, speech work units, retries, and subprocesses remain bounded safety mechanisms. They scale by adding ordered work units and do not impose a universal final-output duration.
- Gemini TTS does not guarantee generated-word timestamps. Phrase timing is the honest fallback when local alignment cannot be validated.
- Gemini availability, quota, latency, visual interpretation, and long-form voice quality remain external limitations.
- One job runs at a time. Full-resolution export remains a separate human-approved action, and nothing is published automatically.

## Earlier public releases

- Initial local ReSono Labs Video Studio workflow with Gemini source analysis, local transcription/rendering, candidate review, narrated drafts, saved revision history, and approval-only export.
