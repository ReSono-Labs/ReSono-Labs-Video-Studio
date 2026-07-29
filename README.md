# ReSono Labs Video Studio

![ReSono Labs Video Studio home screen](docs/images/resono-labs-video-studio-home.png)

ReSono Labs Video Studio is a local video workflow for two kinds of users:

- someone who knows the business goal but wants the AI to make the creative decisions; and
- an experienced creator or agency that knows exactly what it wants but needs the work completed faster.

The default `Assisted` view keeps the path short. `Advanced` reveals precise controls only when the user enables it. Both views use the same validated Gemini, local FFmpeg, review, and export pipeline.

Nothing is published automatically. Original videos are never overwritten.

## Current status

This is an early local release, not a hosted service. The implemented workflow includes local intake, adaptive Gemini planning, source-specific Gemini clip selection, local preview rendering, source-moment review, sequential narrated-draft creation, generated-draft review, bounded revision requests, optional one-time screenshot critique, and approval-only local export.

The broader general-purpose treatment-tool registry, autonomous draft mode, and destination-specific distribution package described in the planning documents are not complete. There is no external-platform login, automatic posting, cloud project storage, collaboration, or guaranteed performance/virality prediction.

## Requirements

- Linux
- Python 3.11 with the standard `venv` module
- FFmpeg and ffprobe available on `PATH`
- A Gemini API key for planning, analysis, research, narration, and optional critique actions
- Local disk space for uploaded sources, model caches, previews, and exports

The first transcription may download the configured faster-whisper model. Gemini operations can incur usage charges and are never required merely to select or preview a local file.

## Documentation

- [Install and use the application](docs/INSTALL_AND_USE.md)
- [Review release changes](CHANGELOG.md)
- [Configure Gemini models, voices, and TTS](docs/GEMINI_AND_TTS.md)
- [Build on the project with a coding model](docs/DEVELOPING_WITH_A_CODING_MODEL.md)
- [Understand the architecture and safety boundaries](TECHNICAL_SPEC.md)
- [See third-party asset attribution](THIRD_PARTY_NOTICES.md)

Check the local prerequisites:

```bash
python3.11 --version
ffmpeg -version
ffprobe -version
```

## Start the application

```bash
cp .env.example .env
# Edit .env and replace the placeholder with your Gemini API key.
chmod 600 .env
./run.sh
```

Open `http://127.0.0.1:8765`.

`run.sh` creates `.venv` when needed, installs the pinned direct dependencies, and starts the one local FastAPI process. The application reads `GEMINI_API_KEY` from the process environment. When it is not already exported, `run.sh` reads that single value from the ignored project-local `.env`:

```bash
GEMINI_API_KEY=replace-with-your-gemini-api-key
```

`.env` is ignored by Git. Never put a real key in `.env.example`, source code, documentation, screenshots, or logs.

To stop the application, press `Ctrl+C` in the terminal that is running it.

## Update an existing installation

If the application was installed with `git clone`, stop the running server and update the existing checkout:

```bash
git status --short
git pull --ff-only origin main
./run.sh
```

`git pull` downloads only Git changes, not another complete copy of the repository. `run.sh` reuses `.venv/` and installs the pinned requirements each time, so an updated dependency list is applied automatically.

The ignored `.env`, `work/`, `outputs/`, and `.venv/` paths are not replaced by `git pull`. Existing API configuration, local projects, sources, previews, and exports remain in place. Back up `work/` and `outputs/` separately when they matter; Git does not version them.

If `git status --short` shows local source-code or documentation changes, commit or safely preserve those changes before pulling. Do not force-reset a modified installation merely to update it.

Users who installed from a downloaded ZIP do not have Git history or incremental updates. They must download and extract the new ZIP, then copy their private `.env`, `work/`, and `outputs/` directories into the new folder while the server is stopped. Using `git clone` is recommended for future updates.

See the [changelog](CHANGELOG.md) for the behavior included in each update.

The default video-capable model is `gemini-3.6-flash`. To change models for one server run:

```bash
export RESONO_GEMINI_MODEL=gemini-3.6-flash
export RESONO_GEMINI_DIRECTOR_MODEL=gemini-3.6-flash
export RESONO_GEMINI_TTS_MODEL=gemini-3.1-flash-tts-preview
./run.sh
```

Do not put a TTS, image-generation, or video-generation model in `RESONO_GEMINI_MODEL`. Clip selection requires a Gemini model that accepts video input and supports the API features used by this application. See [Gemini and TTS configuration](docs/GEMINI_AND_TTS.md) before changing these values.

## The complete flow

```text
Projects
  → choose a file and write an optional starting goal
  → 1. Plan: saved Gemini planning conversation
  → Analyze becomes available when the saved plan is ready
  → local speech check and word-timestamp transcription when speech exists
  → reduced analysis copy sent to Gemini for source-specific clip selection
  → local boundary correction, framing, captions, and previews
  → 2. Select moments: choose raw excerpts from the original
  → 3. Create drafts: one shared direction, with optional Advanced per-moment overrides
  → create the selected drafts sequentially
  → 4. Review & export: open every generated draft from one results view
  → optional precise changes
  → explicit approval and full-resolution local export
```

### 1. Projects: the landing page

`New video` opens intake. The small local project list loads automatically. `Open project` resumes a saved project from its actual state; it does not rerun Gemini or rendering. A compact three-dot menu on each saved project can rename only its local display label or, after a permanent-deletion confirmation, remove that project's local source, records, drafts, and finished outputs. Project changes are blocked while local processing is active.

Each card shows only the source filename, last activity, simple state, clip counts, and an open action. It is not a hosted dashboard and has no accounts, analytics, search, or publishing.

### 2. New video

`Video file` / `Choose File` selects one MP4, MOV, or MKV from the computer. The browser sends it only to the local FastAPI process. Local code validates it with FFprobe, creates:

```text
work/<project-id>/source.<extension>
work/<project-id>/project.json
```

The original is preserved as the project source.

`What should this video help you achieve?` is an optional starting goal. It is saved in `project.json` as `request.description`. It is not analyzed while the user types and is not a fixed prompt that determines everything. The saved planning interview refines it, and the resulting strategy is later sent to Gemini during clip selection and draft planning.

Examples:

- “Teach new customers how the workflow works.”
- “Turn this customer explanation into credible proof for LinkedIn.”
- “I do not know—help me choose the best use for this footage.”

`Prepare this video` performs local intake only. It does not call Gemini.

### 3. Plan: the Gemini interview

The planning chat is deliberately adaptive instead of a questionnaire.

- Gemini asks at most one useful next question.
- “I don't know” is a valid answer. Gemini recommends a direction and asks only for confirmation or the most important missing decision.
- The user may click `Analyze this video` at any time. “Plan ready” is guidance, not a gate.
- The conversation and structured brief are saved locally in `work/<project-id>/editorial/interview.json`.
- Provider interaction IDs and private reasoning are not saved. Each turn sends the bounded local conversation again with provider storage disabled.
- Gemini's visible chat reply is natural text, not API-enforced JSON. An optional hidden brief update is validated separately; if it is malformed, the reply still succeeds, the conversation is saved, and the previous brief remains available.
- The bounded saved conversation is also passed forward, so analysis does not lose an answer merely because the optional structured brief was not updated.

The brief can contain the outcome, audience, industry context, destinations, desired viewer result, supported key points, tone, call to action, constraints, recommended structure, and duration guidance. Only useful fields need to be filled.

The persistent `Plan` step reopens this conversation later. Changes made after source selection still guide draft creation, but do not silently rerun an already completed source analysis.

`Show advanced controls` lives inside the Current plan card rather than the global navigation. It changes this project from `Assisted` to `Advanced`. Gemini may recommend that option when a user supplies precise production language, but only the user can enable it. `Hide advanced controls` returns to the clean assisted presentation without deleting settings or media.

### 4. Analyze this video

The first click performs the local preparation that Gemini should not do:

1. FFmpeg extracts temporary local audio when an audio stream exists.
2. Faster Whisper checks for usable speech and creates word timestamps.
3. `transcript.json` is saved locally. A silent or non-speech source receives an explicit valid visual-only transcript.

No Gemini upload occurs during that local speech step. `source audio detected` means an audio stream exists; it does not promise that speech was found.

When transcription is ready, analysis advances through the same action:

1. FFmpeg creates a reduced `analysis-proxy.mp4`.
2. The proxy, timestamped transcript or visual-only notice, starting goal, and saved strategy are sent to Gemini.
3. Gemini watches the actual video and returns strict source-specific candidate times, reasons, and seven score dimensions.
4. The remote temporary file is requested for deletion after success or failure.
5. The strict response is saved as `analysis.json`.
6. Local code corrects boundaries to real words when possible, validates visual timestamps otherwise, removes excessive overlap, and calculates the displayed mean score.
7. Local framing, scene handling, captions, audio normalization, and 540×960 previews run.

The application no longer asks Gemini for “up to six.” It retains every strong non-duplicative candidate returned by the validated analysis. There is still no requirement to fill a quota: one, many, or zero can be correct for a source.

### Duration behavior and safety boundaries

The current release removes the known deterministic output-duration bindings:

- selection, local boundary review, and editorial revision now accept any finite positive contiguous interval inside the source;
- long transcript evidence is deterministically sampled across the complete source rather than copied without a bound;
- timed narration uses a variable complete semantic timeline with bounded Gemini speech segments and explicit visually justified silence;
- framing runs in observable 30-second windows; and
- media extraction, proxy creation, Gemini file processing, preview rendering, and export use documented work-scaled safety timeouts instead of a fixed whole-job deadline.

Source intake has no minimum duration and accepts valid videos up to 30 minutes. Bounded provider requests, per-unit timeouts, retry limits, and the 30-minute source ceiling remain safety controls; none is a universal final-output duration rule.

The owner approved the coordinated correction in `GROUNDING-BASELINE.md` (`GB-DA-001-v0.2`). Its target is any positive contiguous output interval inside the source, variable source-evidenced semantic narration segments, explicit intentional silence, candidate-relative timing, bounded ordered visual/context windows, and per-work-unit safety timeouts. Gemini remains the only synthetic voice. Deterministic validation and the real continuous 65.28-second acceptance run pass; subjective human approval and full-resolution export remain separate actions.

### 5. Select source moments

The selection screen shows one suggested source moment at a time. These are raw excerpts from the uploaded video, not generated drafts. Narration and added on-screen text come later.

- `Previous moment` and `Next moment` navigate existing local previews.
- `Select this moment` saves `keep`.
- `Skip this moment` saves `reject`.
- `Decide later` saves `pending`.
- `Why Gemini suggested this moment` reveals its source-specific reason and explainable score.
- `Optional: adjust beginning or end` stays collapsed. `Save timing` validates the range, snaps to words when available, and rebuilds only that preview.
- `Continue with N selected moments` initializes the local revision ledger for those moments and opens draft setup. It does not call Gemini or render a draft.

Decisions live in `project.json`. Editorial lineage lives in `editorial/revisions.json`.

### 6. Create drafts

Draft setup contains only the shared direction and the one creation action. It does not mix generated results into the same screen.

The shared direction applies to all selected source moments:

- audience;
- whether narration is used;
- whether on-screen text is used; and
- in Advanced mode, narration emphasis, text treatment, voice, delivery, optional current research, and an individual source-moment override.

There is no separate `Save direction` button. `Create N video drafts` saves the direction locally first, skips moments that already have drafts, writes the queue into `project.json`, opens `Review & export`, and processes the queue inside the existing one-operation backend. Gemini receives bounded direct-video evidence covering the selected source moment. Longer moments use complete ordered windows rather than one unbounded request. TTS and FFmpeg rendering remain sequential.

The browser is not the queue. Closing or refreshing the page does not cancel or lose the running server-side batch. If the server itself stops, the saved queue is marked retryable. Draft setup creates only the moments that still lack drafts.

In Advanced mode, `Use these settings only for this selected moment` creates a local override. Unchecked direction is shared. Removing the override returns that moment to the shared project direction.

### 7. Results, changes, approval, and files

`Review & export` is the clear home for newly created videos. Every selected source moment has its own status, and `Open generated draft` opens a separate detail view. The results screen does not show setup controls or raw-source decisions.

Statuses name the exact state of that one video: `Not created`, `Waiting to create`, `Creating draft`, `Draft ready to review`, `Draft failed`, or `Final video ready`. One draft never changes the state shown for another.

When a draft fails its narration gates, a prominent full-card `Resolve with Gemini` action appears on that result. Like the later `Request changes` flow, it stays in `Review & export`, preserves the failed attempt, and starts only when clicked. Gemini receives the saved brief and direction, the rejected complete plan, the exact local failure and measurements, and fresh bounded source-video evidence. A replacement becomes a draft only after the same deterministic and direct-video checks pass; a provider interruption leaves the action retryable. While it runs, the project header reports the persisted current milestone—Gemini resolution, validation, narration generation, or local rendering—rather than calling every stage rendering.

A generated-draft detail contains the exact narration script, voice, duration, audio, rendered video, timing details, any saved self-correction lesson, and optional one-time screenshot quality review.

- `Optional AI quality check` reveals `Run one screenshot review`, which sends representative screenshots from the real render to Gemini for one structured critique. It does not modify or retry the video.
- `Request changes` reveals the timestamped correction tools for that selected result. They are not shown before a result exists.
- `Approve and make full-quality video` starts the validated local 1080×1920 export.
- A large `Open finished video folder` button appears only when that export exists. It asks the local application to open this project's fixed output directory; no path is accepted from the browser.

`Request changes` exposes timestamped correction tools:

- mark the current clip or original-source moment;
- describe a bounded change;
- save it locally;
- create a revised narrated draft when the feedback concerns narration or generated text;
- generate a separate visual-only revision for supported source-range, overlay, caption, or source-audio changes; and
- approve that version separately.

Opening `Request changes` or saving a note does not call Gemini. A provider call occurs only when the user explicitly creates the selected revision type. Every prior draft remains available. This is not a free-form timeline: Gemini returns strict plans; local validators and FFmpeg are the only execution path.

Important local files:

```text
work/<project-id>/
  source.<extension>                 preserved original
  project.json                       project, choices, heartbeat, durable draft queue, safe provider failure
  transcript.json                    local word timestamps or visual-only state
  analysis.json                      validated Gemini candidate response
  previews/                          local candidate previews
  editorial/
    interview.json                   saved planning chat and strategy
    brief.json                       strategy/editorial context
    creative-directions.json         shared direction and optional overrides
    revisions.json                   notes, versions, drafts, approvals, artifacts
    frame-manifests/                 bounded source-frame evidence
    narration/                       scripts, WAV audio, and review previews
    quality/                         screenshots and one-time critique records
outputs/<project-id>/                approved full-resolution exports
```

## Research-backed outcome patterns

The interview adapts a small set of patterns instead of pretending every industry needs a different product screen:

| Outcome | Useful structure |
|---|---|
| Teach / how-to | learning promise → ordered explanation or steps → recap / next action |
| Demonstrate | problem or use case → visible workflow → evidence-backed benefit → next action |
| Proof / customer story | situation → action → supported result → invitation |
| Thought leadership | point of view → reason/evidence → implication → discussion prompt |
| Promote / convert | relevant problem → differentiated benefit → proof → one clear CTA |
| Announce / update | what changed → why it matters → who it affects → what to do |
| Engage / story | curiosity or tension → progression → payoff → natural conversation prompt |

These patterns were reviewed against current primary guidance on 2026-07-27:

- [TikTok creative best practices](https://ads.tiktok.com/help/article/creative-best-practices?lang=en) recommends early hooks/propositions, vertical safe-zone design, audio, useful text, and clear calls to action.
- [YouTube audience retention](https://support.google.com/youtube/answer/9314415) emphasizes intros, dips, spikes, and learning from actual viewer behavior; [Shorts analytics guidance](https://support.google.com/youtube/answer/12942217) recommends comparing like formats instead of copying one viral outlier.
- [Meta Reels guidance](https://www.facebook.com/business/ads/facebook-instagram-reels-ads) emphasizes 9:16 creative, audio, and key messages inside safe zones.
- [LinkedIn video guidance](https://www.linkedin.com/business/marketing/blog/linkedin-ads/your-one-stop-shop-for-linkedin-video-ad-tips) recommends front-loading the point, captions/sound-off design, outcome-specific formats, and testing.
- [W3C caption guidance](https://www.w3.org/WAI/perspective-videos/captions/) requires synchronized speech and meaningful sound information.
- [Gemini Interactions documentation](https://ai.google.dev/gemini-api/docs/interactions-overview) explains stateless calls and storage behavior; [structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output) supports the strict JSON contracts used here.

These are decision aids, not guaranteed formulas for views or virality. Source facts and claims still require source evidence or explicit approved claims.

## Privacy and security boundaries

- The server binds only to `127.0.0.1`.
- Sources, transcripts, projects, drafts, and outputs remain local except for explicitly disclosed Gemini calls.
- Clip selection uploads a reduced temporary analysis copy.
- Narrated-draft planning uploads bounded video evidence for the selected clip; long clips use ordered windows. Visual quality review uploads representative rendered screenshots.
- Current web research runs only when explicitly enabled.
- Built-in voice choices are allow-listed. Assisted uses the recommended default; Advanced may choose a listed voice and delivery. There is no voice upload, imitation, or cloning.
- The runtime makes one initial TTS request per validated semantic speech segment, reuses unchanged exact Gemini PCM during correction, and scales the disclosed work allowance without turning it into a final-output duration cap.
- Gemini receives no shell, raw FFmpeg arguments, arbitrary filesystem access, social account, or publishing authority.
- No database, Redis, queue, Docker requirement, account, authentication, analytics dashboard, or automatic posting exists.
- `work/`, `outputs/`, `.env`, `.venv/`, caches, logs, and media artifacts are excluded from Git.
- Gemini API behavior, retention, pricing, quotas, and account terms are controlled by Google. The application requests deletion of temporary File API uploads where documented, but it cannot promise provider-side deletion when the provider reports a failure.

## Tests

```bash
./.venv/bin/python -m compileall -q src tests
node --check src/resono_clipper/static/app.js
./.venv/bin/pytest -q
```

The deterministic suite and a real continuous 65.28-second Gemini narration chain pass. Human review is still required for subjective quality and before full-resolution export; fake clients and structural media checks cannot replace that decision.

## Repository contents and licensing

No uploaded video, transcript, local project, generated draft, output, or real API key belongs in the repository. The bundled MediaPipe face-detector asset is documented in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The project code is available under the [PolyForm Noncommercial License 1.0.0](LICENSE). It permits use, modification, and distribution only for purposes covered by that license. Commercial use requires separate permission from the repository owner.

Because the license restricts commercial use, describe this project as **source-available**, not OSI open source. The bundled MediaPipe detector remains under its separate upstream Apache License 2.0 terms.
