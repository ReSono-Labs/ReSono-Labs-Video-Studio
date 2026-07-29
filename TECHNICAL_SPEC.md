# Technical Specification

This specification describes the smallest implementation that satisfies `SCOPE.md`. It is not permission to expand the product.

## System Shape

```text
Local browser
    |
    | HTTP on 127.0.0.1
    v
One FastAPI process
    |
    +-- validate media with ffprobe
    +-- check for speech and transcribe locally with faster-whisper when present
    +-- request structured multimodal analysis from Gemini
    +-- correct boundaries from local word timings
    +-- analyze scenes/faces locally
    +-- render previews and approved outputs with FFmpeg
    +-- after explicit human submission, request bounded Gemini editorial plans
    +-- run a bounded Gemini creative-director loop, with optional Google Search grounding and natural TTS narration
    +-- render validated versioned editorial previews and optional destination-specific drafts
    |
    v
Local project folders and project.json files
```

There is no general-purpose worker, frontend build process, database, or remote application server. A later named visual treatment may use one isolated local composition renderer, but it is not a second web service and has no authority beyond the typed render request it receives.

## Mandatory AI Ingestion Workflow

The following is the required runtime path from a long video to purpose-built short-video candidates. Phase 1 implements only the first box; the remaining boxes are planned work and must not be replaced by hard-coded clip paths or fixed timestamps.

```text
Local source video
  → local working copy + FFprobe validation
  → speech check + faster-whisper word-timestamp transcript when speech exists
  → 720p analysis proxy + transcript, or explicit visual-only notice
  → Gemini File API and structured multimodal candidate selection
  → local word/pause/sentence boundary correction and overlap removal
  → local scene/framing/caption/audio pipeline
  → reviewable vertical previews
  → user review beside the original and saved timestamped notes
  → Gemini creative-director treatment, optional current-web research, optional natural narration, local validated preview, and user approval
  → user-approved full-resolution export and optional cited destination-specific drafts
```

Gemini is the semantic and visual-content selector. It receives the current source proxy, the current transcript when speech exists (otherwise an explicit visual-only instruction), and the current user request. Its coarse timestamps, reasons, and score dimensions are different for each video. Local code provides validation and editorial safety; it does not substitute a fixed selection algorithm.

Failed narration plans are durable local revision inputs. A clip-specific `Review & export` resolution request reuses the saved voice/delivery and creative direction, reconstructs the original narration prompt, attaches the same bounded source-video windows, includes the rejected complete plan plus exact deterministic failure/measurements, and requests a complete replacement plan. The result passes the same local timeline, evidence, caption, measured-audio, and direct-video gates as an initial draft. Temporary Gemini files are deleted after success or failure; provider interruption preserves the local failed state for another explicit resolution request.

Failed-draft resolution writes its current milestone to the existing `ProjectState.active_operation`: resolving with Gemini, validating the replacement, generating narration, and rendering the local review preview. The browser displays that durable value and the heartbeat is maintained by the existing one-process operation mechanism. Terminal success or failure clears the active operation after the queue item is updated.

The finished-output folder action is a `POST` under the existing project API. The server loads the project, derives exactly `Settings.output_dir / project_id`, requires that directory to contain a finished MP4, and invokes the Linux desktop folder opener with an argument array and no shell. The request accepts no filesystem path. Tests replace the opener through the application factory seam.

Project rename and deletion remain narrow project-home operations. `ProjectState.display_name` is optional so legacy project JSON continues to load; when absent, the UI falls back to the immutable source display filename. Rename validates and atomically saves only this field. Delete accepts a confirmation boolean but no path, acquires the existing one-operation lock, reloads the project, rejects active work, and removes exactly the validated `work/<project_id>` and `outputs/<project_id>` directories. It never follows a caller-selected filesystem target or affects another project.

## Required Runtime

- Linux
- Python 3.11
- FFmpeg and ffprobe available on `PATH`
- A virtual environment inside the repository
- `GEMINI_API_KEY` in the process environment

## Allowed Direct Dependencies

Use only these direct Python packages unless the user explicitly approves a change:

- `fastapi` — local HTTP application
- `uvicorn` — local ASGI server
- `python-multipart` — browser file intake
- `pydantic` — request, project, and AI-response validation
- `google-genai` — Gemini Files, Interactions, structured video analysis, Google Search grounding, and TTS
- `faster-whisper` — local transcription and word timestamps
- `scenedetect` — scene-cut detection (the pinned package already requires OpenCV)
- `mediapipe` — face detection
- `pysubs2` — ASS subtitle generation
- `pytest` — tests
- `httpx` — API tests

Use the Python standard library for paths, JSON, hashing, subprocess execution, logging, concurrency control, and atomic file replacement.

Do not add a package simply to avoid writing a short, direct function.

## Intended Repository Layout

```text
AGENTS.md
README.md
SCOPE.md
BUILD_PLAN.md
TECHNICAL_SPEC.md
ACCEPTANCE.md
PROGRESS.md
DOCUMENT_REVIEW.md
EDITORIAL_PHASE_TWO.md
THIRD_PARTY_NOTICES.md
docs/
  INSTALL_AND_USE.md
  GEMINI_AND_TTS.md
  DEVELOPING_WITH_A_CODING_MODEL.md
requirements.txt
run.sh
src/
  resono_clipper/
    __init__.py
    app.py
    config.py
    models.py
    projects.py
    media.py
    transcribe.py
    select.py
    review.py
    editorial.py                 # Phase 7 local ledger/mapping service; Phase 8–9 additions remain gated
    narration.py                 # Phase 10A bounded script, TTS, and narrated-render service
    agent_loop.py                # Phase 10B typed local tool registry and director orchestration
    social_package.py            # planned Phase 11 grounded draft service
    reframe.py
    captions.py
    render.py
    assets/
      blaze_face_short_range.tflite
    static/
      index.html
      app.js
      styles.css
tests/
  fixtures/
  test_models.py
  test_projects.py
  test_boundaries.py
  test_selection.py
  test_api.py
work/
outputs/
```

`work/` and `outputs/` are runtime data and must be ignored by Git. Do not add more top-level systems.

The bundled BlazeFace Short Range TensorFlow Lite file is the small local MediaPipe detector asset required by the installed MediaPipe Tasks API. It is used only against decoded local frames; it does not download at runtime or send frames to a service.

## Public Repository Boundary

The prospective public repository contains only the application source, tests, governing/public documentation, pinned direct requirements, safe startup/configuration examples, and the attributed bundled detector asset.

The following remain local and untracked: `.env`, `work/`, `outputs/`, `.venv/`, Python/test caches, logs, uploaded source media, transcripts, Gemini/project records, generated screenshots/audio/video, editor/agent state, and operating-system metadata. Public documentation must not contain machine-specific absolute paths, local project IDs, API-key suffixes, cloud project identifiers, source filenames, or source-media hashes from a private acceptance run.

Public-release verification is repository-only. It may use a clean temporary copy and a fresh virtual environment, but it adds no package, build system, container, CI service, remote, hosted deployment, or runtime setting. `THIRD_PARTY_NOTICES.md` records the bundled MediaPipe asset. `LICENSE` contains the user-selected standard PolyForm Noncommercial License 1.0.0; public documentation must not describe the commercially restricted project as OSI open source.

## Configuration

Environment variables:

| Name | Required | Default | Purpose |
|---|---:|---|---|
| `GEMINI_API_KEY` | For Generate | none | Gemini authentication |
| `RESONO_WORK_DIR` | No | `./work` | Project state and temporary media |
| `RESONO_OUTPUT_DIR` | No | `./outputs` | Approved full-resolution clips |
| `RESONO_HOST` | No | `127.0.0.1` | Must remain local by default |
| `RESONO_PORT` | No | `8765` | Local HTTP port |
| `RESONO_WHISPER_MODEL` | No | `small.en` | Local transcription model |
| `RESONO_GEMINI_MODEL` | No | `gemini-3.6-flash` | Video-capable Gemini model |
| `RESONO_GEMINI_DIRECTOR_MODEL` | No | `RESONO_GEMINI_MODEL` | High-reasoning Gemini model for the creative director |
| `RESONO_GEMINI_TTS_MODEL` | No | `gemini-3.1-flash-tts-preview` | Gemini natural-speech model |
| `RESONO_MAX_UPLOAD_BYTES` | No | `2147483648` | Local intake ceiling (2 GiB) |

Do not create a settings screen in version 1.

Model choice is evidence-led, not name-led. The current stable `gemini-3.6-flash` is the baseline creative director because it supports image understanding, structured output, and high thinking. A paid/preview challenger such as `gemini-3.1-pro-preview` may be tested against the same saved frame manifest only when useful. Keep the model that yields the better validated rendered draft and critique result at acceptable latency/cost; local caption rendering and FFmpeg never depend on a “Pro” model.

## Project Storage

Each project uses:

```text
work/<project_id>/
  project.json
  source.<original_extension>
  transcript.json
  analysis.json
  frames/
  previews/
  subtitles/
  logs/
  editorial/
    brief.json
    revisions.json
    research.json                # only after user requests grounded research
    context/                     # temporary bounded local context proxies
    frame-manifests/
      <version_id>.json          # durable source section/time/frame map
    frames/
      <version_id>/source-<section_id>.jpg
    quality/
      <version_id>/<draft_id>/attempt-<n>/render-<section_id>.jpg
      <version_id>/<draft_id>/attempt-<n>/review.json
    narration-corrections/
      <version>-<draft>.json      # prompt, gate failure, concise lesson, and revised plan; no provider ID
    previews/                    # versioned editorial previews
    subtitles/                   # versioned local overlay/caption tracks
    narration/
      <version>-<draft>.wav      # local 24 kHz Gemini TTS audio draft
      <version>-<draft>.mp4      # local narrated review preview
      drafts.json                 # script, evidence, citations, delivery, local artifact paths
    agent/
      decisions.jsonl            # sanitized typed tool decisions; never provider thought content
```

Each separately selected source creates its own project. The supported source duration is greater than zero and no more than 1,800 seconds (30 minutes); there is no source-duration minimum. The application processes one active analysis/render operation at a time, but completed projects remain resumable by their local project URL; this is not a single-run or single-source application.

Approved outputs use:

```text
outputs/<project_id>/<candidate_id>.mp4
```

The working source is a byte-for-byte copy of the selected source. Store its SHA-256 digest and verify that processing does not change it.

Write JSON atomically: write a sibling temporary file, flush it, then replace the previous JSON file.

## Project State Contract

`project.json` follows this logical Phase One shape until a selected candidate is deliberately initialized for the implemented Phase 7 local ledger:

```json
{
  "schema_version": 1,
  "id": "generated-id",
  "display_name": "Optional local project name",
  "created_at": "ISO-8601 UTC",
  "updated_at": "ISO-8601 UTC",
  "status": "ready|analyzing|review|rendering|complete|failed",
  "active_stage": "intake|transcription|selection|boundaries|reframing|preview|export|null",
  "source": {
    "original_name": "video.mp4",
    "working_path": "work/id/source.mp4",
    "sha256": "hex",
    "duration_seconds": 360.0,
    "width": 1920,
    "height": 1080,
    "fps": 29.97,
    "has_audio": true
  },
  "request": {
    "description": "optional user request"
  },
  "candidates": [],
  "warnings": [],
  "error": null,
  "completed_stages": []
}
```

After the implemented Phase 7 initializer seeds a selected candidate, project state includes only this lightweight editorial index; the complete durable records remain in `editorial/*.json`:

```json
{
  "editorial": {
    "brief_path": "editorial/brief.json",
    "ledger_path": "editorial/revisions.json",
    "research_path": "editorial/research.json|null",
    "selected_candidate_ids": ["clip-01"],
    "status": "not_started|reviewing|resolving|ready_for_export|failed"
  }
}
```

The revision ledger schema, evidence requirements, and permitted action values are defined in `EDITORIAL_PHASE_TWO.md`. A project-state index must never duplicate secrets, remote file IDs, hidden reasoning, or arbitrary model text.

During editorial work, the existing global project status remains `review` while waiting for a human, `analyzing` only for the one submitted Gemini/research call, and `rendering` only for a local preview/export. The strict `active_stage` values now include `editorial_review|editorial_resolution|social_package`; their UI/job behavior remains gated until later phases.

### Adaptive planning and per-clip presentation state

`editorial/interview.json` is the durable planning record. It contains validated user/assistant messages, the latest optional structured strategy brief, the user-selected presentation mode, and local timestamps. Interview calls are stateless at the provider boundary: the application sends the full bounded local transcript on each turn and does not save a Gemini interaction ID.

The interview response itself is natural text and is never rejected because optional brief bookkeeping is missing or malformed. Gemini may append a private `<planning_update>` block; local code validates it and updates the brief when valid. When it is absent or invalid, one bounded strict extraction fallback reconciles the saved conversation into the current brief without discarding the natural reply. If extraction also fails, the prior brief remains valid and the UI reports that the conversation was saved but the plan did not change. Strict provider response schemas remain mandatory for this extraction and for candidate selection, editorial plans, narration/timing, quality review, and other outputs that can drive local execution.

Every planning prompt states that this is a local short-video application and that the source has already been uploaded for later parsing. It includes only safe source context: display filename, duration, source audio/speech state, current completed stage, saved goal, and candidate/draft counts. It must not ask whether footage exists.

Planning research is user-controlled. When the user supplies or explicitly asks to inspect a public URL, the planning call may attach `url_context`; when the user explicitly enables current-web research, it may attach `google_search`. Both tools may be combined for that turn. The application extracts returned URL citations/search metadata into the local interview record with request date and displays them near the resulting plan. No external page is treated as source-video evidence, and no research tool is attached merely because a project exists.

The strategy brief records the outcome family, audience, intended destinations, viewer learning/feeling/action, supported facts, tone, constraints, and recommended structure/duration guidance. All fields are optional while the interview is in progress. The first source analysis is allowed only when the persisted interview has `ready: true`; the browser disables its action before then and `POST /analyze` independently rejects a bypass attempt. Readiness has no fixed turn count or required answer format, and uncertainty remains valid input.

`Assisted` is the default presentation mode. `Advanced` reveals existing precise controls but adds no route, model authority, renderer action, or quality bypass. Gemini may return a suggestion to enable it; only the user's explicit mode-change request persists that choice.

The TTS voice is one allow-listed built-in Gemini voice. Assisted mode accepts Gemini's recommendation or the project default. Advanced mode exposes the same small allow-list plus bounded delivery guidance. Neither mode accepts a provider voice ID outside the allow-list, uploaded voice data, cloning, impersonation, or narration without an explicit draft action.

`editorial/creative-directions.json` contains one shared direction and only the candidate overrides the user explicitly creates. The effective direction for a candidate is its override when present, otherwise the shared direction.

Project status continues to protect the single running operation, but the UI must derive result state from each candidate's revision history and artifacts. `completed_stages` is never evidence that every candidate has a draft.

A multi-clip draft request owns the existing operation lock once and invokes the existing candidate narration workflow sequentially. It must not create parallel Gemini, TTS, FFmpeg, or export work. A failure is recorded against the active candidate; completed drafts remain available and unstarted candidates remain retryable.

`project.json` also contains one optional `active_operation` and one optional local draft queue. `active_operation` records an opaque operation ID, operation kind, stage, milestone, started/heartbeat timestamps, completed/total work counts, the current bounded unit, current candidate ID, a durable cooperative-cancel flag, and safe retry/provider-failure information. It is updated atomically at meaningful stage and work-unit boundaries and at a bounded interval during long work. The draft queue records candidate IDs and per-item states only; it is not an external queue service. Browser polling observes these records but never owns them. Cancellation finishes the current bounded unit, preserves validated artifacts, and makes the operation retryable from saved work.

Each candidate must contain:

```json
{
  "id": "clip-01",
  "coarse_start": 42.0,
  "coarse_end": 83.0,
  "start": 41.62,
  "end": 83.24,
  "title": "Short descriptive label",
  "reason": "Why this is a complete useful moment",
  "transcript": "Exact selected transcript",
  "scores": {
    "hook": 4,
    "self_contained": 5,
    "value": 4,
    "ending": 5,
    "energy": 3,
    "visual_interest": 3,
    "request_fit": 5,
    "overall": 4.14
  },
  "framing_mode": "null|tracked_crop|fit_blur",
  "decision": "pending|keep|reject",
  "preview_path": "relative path or null",
  "output_path": "relative path or null"
}
```

Pydantic validates loaded state and Gemini responses. Reject malformed or out-of-range data; never silently coerce dangerous timestamps.

`framing_mode` is `null` when Phase 3 persists a selected candidate. Phase 4 sets it to `tracked_crop` or `fit_blur` after scene and face analysis.

## Local HTTP Contract

All routes are under one FastAPI application.

| Method | Route | Behavior |
|---|---|---|
| `GET` | `/` | Return the single local UI |
| `GET` | `/api/projects` | Return safe, small local project summaries for the project home only; no search, filtering, mutation, or cross-project analytics |
| `POST` | `/api/projects` | Accept one multipart video, validate it, copy it to a new project, return project JSON |
| `GET` | `/api/projects/{id}` | Return current project JSON for polling and resume |
| `PATCH` | `/api/projects/{id}` | Rename only the project's local display name; source metadata and media remain unchanged |
| `DELETE` | `/api/projects/{id}` | After explicit confirmation and while idle, delete only this project's validated work/output directories |
| `POST` | `/api/projects/{id}/analyze` | Start the one allowed analysis job only after the persisted planning interview is ready |
| `PATCH` | `/api/projects/{id}/candidates/{candidate_id}` | Change decision and/or bounded start/end values |
| `POST` | `/api/projects/{id}/render` | Render only candidates whose decision is `keep` |
| `POST` | `/api/projects/{id}/retry` | Retry the failed current stage without discarding completed stages |
| `POST` | `/api/projects/{id}/operation/cancel` | Persist a cooperative stop request; finish the current bounded unit and retain completed work |
| `GET` | `/media/{id}/{path}` | Serve only resolved files inside that project’s preview/output allowlist |

The following routes are planned only for Phases 7–10. They remain part of the same FastAPI application and must not be added early:

| Method | Route | Behavior |
|---|---|---|
| `GET`, `PATCH` | `/api/projects/{id}/editorial/brief` | Read or save the bounded editorial brief |
| `GET`, `POST` | `/api/projects/{id}/candidates/{candidate_id}/editorial/notes` | Read or save a validated timestamped note; saving never runs AI or rendering |
| `PATCH`, `DELETE` | `/api/projects/{id}/editorial/notes/{note_id}` | Edit readiness/content or delete one local note |
| `POST` | `/api/projects/{id}/candidates/{candidate_id}/editorial/resolve` | Explicitly submit ready notes for the one allowed bounded editorial job |
| `PATCH` | `/api/projects/{id}/editorial/versions/{version_id}` | Record human approval, rejection, or return-to-review; never alters parent version |
| `POST` | `/api/projects/{id}/editorial/versions/{version_id}/social-package` | Explicit user-triggered post-draft/research job after approval |

Long operations execute in one application-managed background thread. A process-wide lock permits only one analysis or render operation. A conflicting request returns HTTP 409 with a useful message. Before acquiring that lock, `POST /analyze` loads the local interview and rejects the request unless its persisted readiness flag is true. Once allowed, it owns the lock and calls the existing transcription, selection, boundary, framing, and preview services in order, skipping valid completed stages. A user-started multi-clip draft endpoint likewise owns the lock once and processes its durable queue sequentially.

Do not add WebSockets. The UI polls `GET /api/projects/{id}` every two seconds while work is active. A transient polling error changes the displayed connection state and retries with bounded backoff; it does not stop polling permanently or start another operation.

## Interface Contract

The single page is stateful and focused, not a single endlessly expanded form:

1. **Project home:** the initial local view shows two clear choices: `New video` and one compact card per saved local project. A card contains only the project display name (falling back to source name), last local activity, plain state, candidate/draft count when known, `Open project`, and one unobtrusive overflow menu for rename/delete. It is a local resume picker—not a dashboard, history-management product, search surface, bulk-action surface, or analytics view.
2. **New video:** file picker and optional request. Hide this view after a saved project is resumed; expose a small `Projects` link instead.
3. **Phase 1 review:** one candidate at a time, labelled `Clip N of M`, with one player and a short plain-language reason. `Keep this clip` and `Skip this clip` sit with the current clip as the primary decision; `Back` and `Next` are secondary navigation. The optional start/end adjustment is collapsed and never shown as a row of competing buttons.
4. **Phase 1 summary:** show kept/skipped/undecided counts. `Continue to Phase 2` is the sole primary forward action when at least one clip is kept. `Export current clip` remains secondary and clearly means a plain Phase 1 source export.
5. **Phase 2 creative workspace:** entered only by the explicit handoff. Show one shared project direction by default and one `Create drafts` action. Assisted mode keeps research, voice, per-clip overrides, timing, and visual-only controls hidden; Advanced may reveal the bounded existing choices.
6. **Phase 2 execution:** the single action saves direction and processes kept clips sequentially through the durable local queue. Each clip shows its own waiting/creating/ready/failed state. It never runs merely because direction was edited or saved.
7. **Results:** one project-level overview is the default resume destination when a draft or final exists. Each kept clip exposes its current preview, exact script/voice when used, safe failure/retry, `Request changes`, approval, and final local file. Precise correction controls appear only after `Request changes`.

Keep explanation, raw transcript, score dimensions, source metadata, local project IDs, and advanced optional brief fields behind disclosures. Do not expose them as the primary workflow.

When Phases 8–10 are active, the same page additionally contains one compact editorial workspace for the selected candidate:

1. Original source player with source timestamp
2. Candidate/revision player with candidate-relative and source timestamp
3. A saved timestamped-note list with the limited documented intents
4. A local editorial brief and explicit research opt-in
5. An explicit `Resolve issues` control enabled only for ready notes
6. Version lineage, source-evidence summary, and approve/reject/return-to-review controls
7. Editable/copyable, destination-specific drafts only after user approval

The page remains one page. It must not grow a multitrack timeline, drag-and-drop editor, dashboard, project history-management surface, account controls, or social publishing controls.

The user-approved review-flow correction permits an explicit local Phase 1→2 handoff and local request capture. It must not start a Gemini request, upload media, or start an FFmpeg job. `Generate improved preview` remains a separate Phase 9 action with its own disclosure and must never be confused with navigation or Phase 1 export.

After project creation, put the project ID in the page URL query string using `history.replaceState`. Loading a URL with a valid project ID resumes that project. The project home may read safe local project summaries to offer an `Open project` action; do not build a project dashboard or history-management screen.

Do not add navigation, a dashboard, a timeline, drag-and-drop editing, theme controls, or advanced settings.

## Processing Pipeline

### Stage 1: Intake

1. Accept a single uploaded file.
2. Sanitize the display name; generate the actual project filename independently.
3. Copy the upload to the project directory without changing media bytes.
4. Compute SHA-256.
5. Run ffprobe and validate:
   - supported readable video stream
   - positive duration no greater than 1,800 seconds (30 minutes); there is no source minimum, and the current six-minute real source is only the acceptance fixture
   - nonzero width, height, and duration
6. Reject invalid media with a plain-language message.

### Stage 2: Local Transcription

1. When an audio stream exists, extract 16 kHz mono PCM audio to a project temporary file.
2. Run `faster-whisper` using `small.en`, CPU, `int8`, VAD enabled, and word timestamps enabled.
3. Persist:
   - segment text and timestamps
   - individual word text, start, and end
4. Ensure timestamps are monotonic and inside the source duration.
   - Faster Whisper may occasionally return a nonblank word with an exact zero-length interval at the same start as the following valid word. Split that following interval deterministically between the two words, preserving both words and strict ordering.
   - Continue rejecting missing, negative, reversed, blank, non-monotonic, or otherwise irreparable word timings.
5. Remove the extracted PCM file after a valid transcript is persisted.

When no audio stream exists or Whisper finds no usable speech, persist a valid empty local transcript and an explicit project warning, then continue in visual-only mode. Do not retry Whisper indefinitely, invent words, captions, music, or speech. Gemini remains mandatory: it receives the actual reduced video and an explicit statement that it must choose visual self-contained moments without relying on a transcript.

Do not add speaker diarization in version 1.

### Stage 3: Multimodal Candidate Selection

1. Create an analysis proxy only after the user clicks Generate:
   - H.264 MP4, with AAC only when the source has audio
   - preserve aspect ratio
   - maximum 1280×720 without upscaling
   - approximately 2.5 Mbps video and 128 kbps audio
2. Upload the analysis proxy through the Gemini File API.
3. Wait for the remote file to become active with an explicit timeout.
4. Send the proxy, bounded ordered transcript evidence, user request, score definitions, outcome-driven duration policy, and response schema to `RESONO_GEMINI_MODEL` through the Gemini Interactions API. When the transcript does not fit one bounded request, locally create timestamp-preserving ordered evidence windows and aggregate only validated source-time results.
5. Request every strong, non-duplicative candidate supported by the source and saved strategy. Do not request or fill a fixed quota.
6. Require timestamps in seconds and integer dimension scores from 0–5.
7. Validate the response with Pydantic.
8. Save the raw validated response to `analysis.json`.
9. In a `finally` path, request deletion of the uploaded Gemini file whether analysis succeeds or fails. Retry deletion once; if confirmation still fails, add a visible project warning.
10. Remove the local analysis proxy after a validated response is persisted. Preserve it temporarily after failure only when it is needed for Retry.

The system prompt must include:

```text
Select self-contained excerpts from the provided source video.
Use spoken meaning, audio delivery, visible action, expressions, on-screen
content, and the user's request. Do not rewrite speech, invent a call to
action, or claim to predict virality. A candidate must begin intelligibly,
finish a complete thought, and contain a clear reason to watch. Return no
candidate rather than forcing weak material.
```

Gemini returns coarse candidates. When a word transcript exists, its timestamps are never used directly for final cuts and local words/punctuation refine them. For visual-only sources, the validated Gemini timestamps are retained as the source-specific visual candidate boundaries; no generic timestamp rule or fake transcript is substituted.

The structured Gemini response contains only:

```json
{
  "candidates": [
    {
      "coarse_start": 42.0,
      "coarse_end": 83.0,
      "title": "Short descriptive label",
      "reason": "Why the excerpt is complete and worth watching",
      "scores": {
        "hook": 4,
        "self_contained": 5,
        "value": 4,
        "ending": 5,
        "energy": 3,
        "visual_interest": 3,
        "request_fit": 5
      }
    }
  ],
  "insufficient_reason": null
}
```

Every shown field is required except that `insufficient_reason` may be null. Reject additional fields. Gemini does not return `overall`, a rewritten transcript, caption text, framing decisions, or publishing copy. Build the candidate transcript locally from aligned words.

Persist each validated-and-corrected candidate with `framing_mode: null`. Phase 4 is responsible for adding the final framing decision.

### Stage 4: Boundary Correction and Ranking

For each validated candidate:

1. Clamp coarse times to the media duration.
2. Find transcript words overlapping the proposed range.
3. Snap start and end to actual word boundaries.
4. Prefer punctuation boundaries or a silence of at least 300 ms.
5. The start may extend backward by at most three seconds to avoid beginning mid-sentence.
6. The end may extend forward by at most three seconds to finish a thought.
7. Require a finite positive contiguous interval fully contained in the source. Do not impose a universal minimum, maximum, or preferred output duration.
8. Require the interval to preserve the complete source-supported thought or visual sequence selected for the saved goal. Reject speech candidates with no aligned words or incoherent transcript fragments.
9. When two candidates overlap by more than 60% of the shorter candidate, keep the higher-scoring candidate.
10. Sort by overall score and retain every candidate left after validation and overlap removal.

Compute `overall` locally as the arithmetic mean of the seven dimensions, rounded to two decimals. Do not accept an AI-supplied overall score.

User adjustments must remain finite, ordered, positive, contiguous, and within the source duration. When words exist, adjustments snap to the nearest known word boundary before rendering. Visual-only adjustments retain locally validated numeric boundaries. No universal output-duration rule is applied.

### Stage 5: Scene and Framing Analysis

1. Detect scene cuts with PySceneDetect within each candidate.
2. Partition each candidate into consecutive work windows of at most 30 seconds, then detect scenes and analyze face position within one window at a time. Sampling retains the existing four-frames-per-second quality target. Each completed window advances the durable current-unit, completed-unit, and heartbeat record; cancellation is observed before the next window.
3. A dominant face requires:
   - detection confidence of at least 0.60,
   - exactly one qualifying face in at least 70% of sampled frames,
   - a second qualifying face in no more than 20% of sampled frames,
   - and a safe 9:16 crop at the detected positions.
4. Choose `tracked_crop` only when the dominant-face rule passes in every scene and the source is wide enough for a 9:16 crop.
5. Otherwise choose `fit_blur`.

Use the bundled local BlazeFace Short Range detector asset at `src/resono_clipper/assets/blaze_face_short_range.tflite`. The asset is part of the local renderer, not a new service, setting, model download, or remote upload.

Set the candidate’s previously null `framing_mode` to the selected value before preview rendering.

For `tracked_crop`:

- Calculate the face-center target in source coordinates.
- Associate detections by choosing the qualifying face center nearest the prior accepted center within the same scene.
- Reject an association jump greater than 35% of source width; use `fit_blur` for the entire candidate if association becomes unreliable.
- Use the middle 40% of the crop width as a deadband so small movements do not move the camera.
- Smooth target movement with an exponential moving average starting at alpha `0.12`.
- Limit target-center movement to 3% of source width per sampled step and interpolate between samples.
- Reset tracking at scene cuts.
- Clamp the crop inside source bounds.
- Do not zoom dynamically.

For `fit_blur`:

- Scale a blurred copy to fill 9:16.
- Center a sharp, aspect-preserving copy on top.
- This is the mandatory fallback for multiple faces, missing faces, screen content, uncertain tracking, or unsafe cropping.

There is no active-speaker switching or split-screen compositor in version 1.

### Stage 6: Captions

When local word timings exist, create one ASS subtitle track from them:

- Maximum two lines
- Target no more than seven words per phrase
- Break at punctuation, pauses of 400 ms or more, or length limit
- Script resolution 1080×1920
- DejaVu Sans Bold at 64 px
- White text with 6 px dark outline and 2 px shadow
- `#FFD400` as the one fixed active-word color
- Position above the lower platform-safe area
- Horizontal margins of 100 px and bottom margin of 260 px
- Keep text within 80% of frame width
- Do not add emojis automatically

Caption text must remain verbatim apart from whitespace cleanup. Do not rewrite the speaker. For visual-only sources, create an empty ASS track solely to preserve the renderer path; it must contain no visible caption events.

### Stage 7: Audio and Preview Rendering

Use FFmpeg filter graphs constructed as argument arrays, never shell strings.

For every candidate:

- Apply the selected framing mode
- Burn in ASS captions
- When source audio exists, normalize it using FFmpeg loudness normalization targeting approximately `-14 LUFS`, true peak no higher than `-1.5 dB`
- When source audio does not exist, map no audio stream; do not add silence or synthetic audio
- Produce a 540×960 H.264 preview, with AAC only when source audio exists
- Write the exact argument array and safe failure outcome to `logs/render.jsonl`
- Write to a temporary preview filename, validate its video/audio streams and dimensions with ffprobe, then atomically publish the final preview

Record the exact FFmpeg arguments in the project log without exposing secrets.

FFmpeg work limits scale with the media interval and retain a six-hour hard safety ceiling: preview render is `max(120, ceil(duration × 8))` seconds and full-resolution render is `max(120, ceil(duration × 12))` seconds. Local audio extraction uses `max(120, ceil(duration × 2))`; analysis and editorial proxy creation use `max(120, ceil(duration × 4))`. Remote Gemini file processing starts at 300 seconds and scales at two seconds per source-media second up to one hour. These are work-unit safety limits, not output-duration eligibility rules. ffprobe remains a short validation unit and must verify the rendered duration within 0.10 seconds before publication.

### Stage 8: Review and Full Export

- The user reviews previews and marks candidates Keep or Reject.
- Boundary edits invalidate and regenerate only that candidate’s preview.
- Render only `keep` candidates.
- Export 1080×1920 H.264 video to the output directory, with AAC audio only when the source has audio.
- Use a temporary output filename and atomically rename only after ffprobe validates the completed file.
- Never overwrite an existing output; add a deterministic numeric suffix when needed.
- Verify the working source SHA-256 after export.

### Planned Stage 9: Editorial Ledger and Timestamped Review

The Phase 7 local model/ledger/mapping portion of this stage is implemented under the recorded 2026-07-23 sequencing exception after real selection and preview completion. The same user authorization permits the Phase 8 local review interface and note persistence; a Gemini request, media upload, revision render, and every Phase 9–11 action remain prohibited until Phase 6 passes and the user explicitly authorizes the next phase.

1. Create `editorial/brief.json` and `editorial/revisions.json` atomically below the current project.
2. Seed a user-selected Phase One candidate as a versioned immutable record with source hash, source start/end, parent version, preview path, and Phase One analysis reference.
3. Save user notes with `source_time`, optional `candidate_time`, intent, concise text, readiness, created/updated times, and current version ID.
4. Map a candidate-relative note to source time as `revision.source_start + candidate_time`; validate both values against the actual current version duration.
5. Do not call Gemini, create a proxy, or render media while a note is created, edited, deleted, or merely marked ready.
6. Once a candidate is seeded in the editorial ledger, reject the older Phase One numeric-boundary endpoint for that candidate. Its immutable v1 record and current review player must remain aligned; later boundary changes belong to the timestamped-note/Phase 9 path.
7. On explicit submission, select context deterministically:
   - interior note → candidate proxy;
   - requested start/end expansion → original source interval from the minimum candidate/note source time minus 5 seconds through the maximum candidate/note source time plus 5 seconds;
   - `remove_second_half` → candidate context and a request for one earlier contiguous end.
8. Clamp context to source duration and split context longer than 120 seconds into deterministic ordered proxy windows. Each provider window remains no longer than 120 seconds, but the windows must collectively cover the complete requested context with validated continuity. Record every exact context bound used in the next revision request record.

### Stage 10: Bounded Editorial Analysis and Local Revision

This stage is implemented in Phase 9. Gemini does not receive a shell, desktop, filesystem path, raw FFmpeg arguments, or ability to operate the computer. The later Phase 10 agent loop may make typed calls to the local allow-list described in Stage 13.

1. Display a new disclosure before upload identifying whether the candidate proxy or a bounded source-context proxy will be uploaded.
2. Produce that proxy locally; omit source audio where absent and do not upload the full original unless a future explicitly approved scope change requires it.
3. Upload the proxy through the same Gemini Files lifecycle used for Phase One, request strict structured output, and delete the remote file in `finally` after success or failure.
4. Send: source hash, candidate/version ID, exact uploaded source interval, ready notes, relevant aligned transcript words when available, editorial brief, and the response schema from `EDITORIAL_PHASE_TWO.md`.
5. Accept only `approve_as_is`, `adjust_contiguous_range`, or `needs_user_clarification` and only one finite positive contiguous source range contained in the complete ordered uploaded context. Do not impose a universal output-duration range.
6. Require source-time evidence for every boundary and overlay. If the source is visual-only, reject `spoken_captions`; if it has no audio, reject any audio operation other than `none`.
7. Reject unsupported effect, B-roll, music, publication, or untyped tool-execution request before rendering runs. Natural narration is a separate Phase 10A contract, not an implicit plan field.
8. Record the sanitized validated plan as a new ledger version, render a new 540×960 preview locally, then wait for human approval. Never overwrite a parent preview or original candidate.

### Stage 11: Source-Supported Caption, Overlay, and Existing-Audio Treatment

This stage is implemented only in Phases 9–10.

- Existing spoken captions still derive verbatim from locally aligned transcript words; Gemini can request only the documented fixed style/emphasis.
- A visual-only source may show one fixed editorial overlay only when the plan links it to visible source-time evidence. It is not a transcript or simulated speech.
- The renderer may use existing-source audio cleanup and two-pass `loudnorm` before the existing output encode. It must never generate music, silence, or replacement audio. Phase 10A may mix an explicitly approved Gemini TTS narration draft by the separate contract below.
- Preserve source-visible UI in screen demos; use the existing safe framing modes rather than a new layout engine.

### Stage 12: Gemini Creative-Director Narration Draft

This is the active Phase 10A slice. It is intentionally a separate artifact from the source clip, caption track, and editorial plan.

1. The local service creates a compact frame manifest from the selected source interval before the director request. It contains only locally extracted source screenshots at meaningful visual changes, each with a stable section key and exact source/candidate time. The local UI discloses that those images, the local brief, selected notes, and optional research choice—not the source or preview video—are sent to Gemini.
2. The director request uses a current Gemini thinking model and strict JSON. When the user enabled `grounded_research_enabled`, it also enables Gemini `google_search`; otherwise no web research tool is attached.
3. The director output is a frame-labelled `NarrationPlan`: exact text, one delivery instruction, named built-in voice, concise treatment rationale, source evidence for every factual proposition, and one logical treatment section per manifest section. Each section names the source-frame key, source time range, visible action it observed, narration/caption intent, and safe placement. It may not return thought content, code, filesystem paths, FFmpeg filters, links to media, a voice clone, music, a transcript, or unsupported product claims.
4. This original single-script contract remains readable for historical drafts only. New duration-agnostic drafts use Stage 12B semantic segments. Each bounded provider request has a strict payload limit, but no total script word/character cap may reject an otherwise valid complete output. All speech still requires no speaker impersonation, no unsupported factual claim, source-evidence coverage, and current-research citation coverage when used.
5. The TTS request is sent to `RESONO_GEMINI_TTS_MODEL` with a built-in allow-listed voice and the exact script/delivery instruction. The client writes returned 24 kHz 16-bit mono PCM as a local WAV using the standard library. It never stores the API key, a remote audio ID, hidden reasoning, or a provider interaction identifier in project files.
6. FFmpeg creates a separate 540×960 narrated preview. A silent source gets narration as its sole audio stream. A source with audio gets the existing track trimmed and ducked under narration; no music is added. The source video and parent preview remain unchanged.
7. The user can play the WAV, read/edit-or-reject the exact script, play the narrated preview, view citations/evidence, read the saved pre-render learning record when a correction occurred, generate another draft, or click `Use this voice`. Only that approval creates a 1080×1920 narrated final output.
8. A restart never reruns a provider request. During one explicit user-started narration action only, a deterministic plan/pacing gate may continue the active Gemini interaction up to two times with the exact gate failure. Each correction must return a concise failure explanation, one reusable better upfront instruction, and a complete revised plan. The local correction record contains the prompt, structured plans, gate failures, and lessons; it never contains a provider interaction ID or private reasoning. All scripts, voice drafts, audit records, and artifact paths are local and versioned.

### Stage 12B: Timed Narration and Caption Treatment

This user-authorized correction supersedes the fixed four-beat contract for every new draft. Local code first builds a complete source-frame manifest, exposes it to Gemini through bounded ordered windows, and aggregates only validated window results. Every provider timing field declares `timebase: "candidate_relative"`; absolute source time is derived locally as `version.source_start + candidate_time`. Numeric range must never be used to guess a timebase.

Gemini returns a variable ordered sequence of semantic timeline segments. A `speech` segment contains a candidate-relative visual interval, matching manifest section keys, concise visible-action label, exact spoken text, optional exact caption phrase, one highlighted term when text is used, safe placement, and one caption mode: `none`, `phrase`, `word_sequence`, or `hold_to_segment_end`. An `intentional_silence` segment contains the interval, matching visible evidence, and the reason speech would harm that moment. The combined segments must cover the candidate from zero through its exact duration without overlap or uncovered time. There is no fixed segment count, segment duration, word quota, opening tolerance, closing tolerance, or global silence-gap threshold.

The service sends each speech segment to the selected allow-listed built-in Gemini TTS voice as one bounded semantic request per plan attempt. The request allowance scales with validated speech work units, while the planning repair loop remains capped at two correction turns and is disclosed. Accepted PCM is cached by exact text, voice, and delivery direction so an unchanged segment is reused. Before scheduling, local code records exact PCM duration from decoded bytes and measures audible start/end. Neither the returned Gemini PCM nor the source video is time-stretched to conceal a timing error.

If a plan validator or measured pacing gate rejects the result, the active Gemini interaction receives the exact sanitized conflict and must return a concise explanation, one reusable better upfront instruction, and a complete replacement semantic plan. This remains capped at two correction turns per explicit user action and never persists a provider ID or private thought trace. Local code composes accepted PCM at the validated candidate-relative offsets and records scheduled start/end plus explicit silence coverage.

The ASS renderer uses the existing clean sans-serif treatment, two-line limit, high contrast, and restrained emphasis. `word_sequence` is permitted only when Faster Whisper alignment of the exact generated text to the finished Gemini PCM passes validation. Without validated word alignment, `phrase` and `hold_to_segment_end` use the measured full speech interval; the renderer must not fabricate evenly divided word timing. The user reviews the semantic plan, measured WAV, captioned preview, and only then may approve a versioned 1080×1920 output.

#### Source Frame Manifest Contract

The selected source video stays local. Before an editorial plan, a direct local frame extractor builds a versioned `editorial/frame-manifests/<version_id>.json` and stores its JPEGs in `editorial/frames/<version_id>/`. It partitions the complete selected interval into as many ordered sections as meaningful visual changes and coverage require. The extractor always includes the opening and closing; it supplements them with locally detected changes and coverage samples so no long interval is silently unrepresented. It does not call Gemini and does not claim that a local scene change is a semantic edit.

Provider input is separately bounded: the complete local manifest is divided into ordered request windows of no more than the approved per-request image/context limits. Adjacent windows retain a stable overlap anchor or equivalent deterministic continuity proof. Aggregation rejects missing, duplicated, reordered, hash-mismatched, or out-of-range windows. The local manifest, not Gemini session state, is the durable complete record.

Each manifest section has this durable shape:

```json
{
  "id": "section-03",
  "source_start": 188.0,
  "source_end": 198.0,
  "candidate_start": 20.0,
  "candidate_end": 30.0,
  "sample_source_time": 193.0,
  "source_frame_path": "editorial/frames/clip-01-v2/source-section-03.jpg",
  "selection_reason": "local_visual_change|coverage_sample|opening|closing",
  "visible_action": null
}
```

Gemini’s bounded image-only director passes fill `visible_action` and associate every semantic timeline segment with manifest section IDs in candidate-relative time. Local code derives the complete ordered overlapping-section list, converts to source time locally, validates containment, and rejects an unknown section reference. The saved manifest is then read by the renderer, the image critic, a later retry, and the UI; it never requires re-uploading or re-ingesting the original clip merely to recover the visual sequence.

### Stage 12C: Auditable Single Visual Review

This is the user-authorized Phase 10B2 slice. It is one image-based quality review for a real rendered draft, not a generic image-generation system and not an unlimited autonomous agent. For each explicit review action, the local service extracts a representative screenshot set from the actual 540×960 preview using the persisted section keys/times: opening/hook, each caption or treatment change, important visual transition, middle, and closing. It submits only those images, their matching labeled source frames, sanitized treatment/brief metadata, and deterministic local timing facts to Gemini using `thinking_level: "high"`; it does **not** submit the full source or rendered video for quality review. The critic returns strict `QualityReview` JSON only. It never returns or stores private thought content, a provider thought signature, source code, shell commands, filesystem paths, generated image prompts, or a final-export command.

`QualityReview` contains: the version/attempt ID; six 0–5 rubric scores (visual-to-voice correspondence, end-to-end audio flow, caption legibility/safe placement, source integrity, hook/structure, and restrained social polish); A–F grade; `ready_for_human_approval`; timestamped findings tied to sampled frames or preview time; why each finding harms the viewer experience; a bounded correction request; and `reusable_prompt_instruction`, the clear upfront instruction that would have avoided the failure. The result must distinguish a visible fact from a suggested creative improvement. The local record preserves this review and the matching sample-frame paths so a later rerun can understand the decision without relying on Gemini memory.

The critic receives the persisted manifest’s visible-action labels and corresponding output screenshots once. The paths and review JSON are stored below `editorial/quality/<version_id>/<draft_id>/attempt-1/`; `revisions.json` stores the safe relative review path, grade, readiness, and summarized findings. A later user-requested review is a new independent single review; it does not continue or trigger a prior run.

An A recommendation is allowed only when no critical finding remains and every visual rubric score is at least 4/5. It is still only a recommendation: final export requires the existing explicit human approval. The local validator rejects a critique whose evidence lies outside the preview, whose lesson is absent after a failure, or whose correction requests a prohibited capability. The review always stops after one critique and records its grade, failure, why it mattered, suggested next change, and reusable instruction. Audio duration, complete semantic timeline coverage, and media integrity are validated locally from the rendered media facts; the image critic must not claim it heard or judged voice quality. It cannot retry, regenerate, render, self-export, publish, create B-roll, make fake test images, add music, clone a voice, or access an arbitrary tool.

### Stage 13: Gemini Agent Loop and Local Tool Registry

This is the planned Phase 10B architecture. The embedded application uses Gemini Function Calling directly because Gemini API Function Calling plus Google Search grounding is the supported path for an app-hosted agent. A local MCP adapter is optional later for Gemini CLI and must expose exactly the same tool schemas; it is not how the browser application gains control.

Allowed tools, all implemented as typed local functions:

| Tool | Purpose | Hard limit |
|---|---|---|
| `inspect_clip_context` | Return source-bounded duration, transcript/evidence availability, notes, brief, and existing artifacts. | No file bytes or arbitrary paths. |
| `propose_treatment` | Persist a strict named treatment draft. | One of the documented treatment names; no code/effects. |
| `render_treatment_preview` | Render a validated local treatment. | One 540×960 versioned preview. |
| `inspect_rendered_preview` | Return ffprobe facts and approved sampled-frame facts. | Read-only, no external upload unless the critique call is disclosed. |
| `create_narration_draft` | Execute the Stage 12 narration flow. | Exact script and built-in voice only. |
| `request_final_export` | Render a final artifact. | Requires an explicit human approval token until a later scope revision. |

Agent rules:

1. The maximum is six tool turns per requested draft and one critique correction render. Every call has a time limit and schema validation.
2. Google Search is attached only when the user enables current research. Search results inform audience language, current format, and post strategy; product facts still require local source evidence or approved claims.
3. The application keeps provider state only for the active interaction. It stores a local sanitized record of the prompt class, selected tool, arguments after path/secret removal, validation result, citations, model identifier, and returned usage where available. Never persist provider thought blocks/signatures or remote file IDs.
4. The renderer sees a treatment object, not model-generated source code or arbitrary commands. A future Remotion worker can render only a listed treatment/parameter schema and returns an MP4 path verified by local code.
5. The final result is always source-grounded and has a local human-auditable lineage. Automation may remove mid-run clicks only after the same steps pass the autonomous-mode readiness gates; it does not silently publish.

### Planned Stage 14: Grounded Distribution Package

This stage is implemented only in Phase 11 after human approval of an editorial version.

1. If the saved editorial brief does not explicitly enable current research, request post drafts from the approved clip/brief only and label them as uncited creative drafts.
2. If research is enabled, invoke Gemini Google Search grounding only for this explicit request and retain returned search-query metadata, source title, URL, citation/support, and request date in `editorial/research.json`. Saved user reference URLs are context only and are not fetched/crawled automatically.
3. Return strict JSON with selected-platform title/hook, caption, CTA, conservative hashtags, optional factual thumbnail text, claims, citations, and limitations.
4. Validate that original-source claims have local evidence and current/research claims cite a saved external source. Reject or remove unsupported claims.
5. Display the result as editable/copyable text. Do not add an account, credential, scheduler, publisher, analytics collector, or engagement prediction.

## Resume and Failure Behavior

- Save state after every successful stage.
- A valid completed stage is skipped on retry.
- If a stage fails, set project status to `failed`, preserve completed artifacts, and store a safe user-facing error.
- Provider failures preserve safe typed details when supplied: operation, candidate, model, HTTP status, provider reason/quota category, and retry-after. Never persist a credential, prompt, request payload, response body, or provider thought content.
- On server startup, convert any stale `analyzing` or `rendering` state left by an interrupted process to `failed` with a retryable interruption message.
- Logs may include stack traces locally but must not include `GEMINI_API_KEY`.
- Network errors receive at most two retries with short backoff.
- FFmpeg, ffprobe, transcription, provider polling, and render calls have explicit per-unit or work-scaled timeouts. A timeout is a safety control for a bounded observable unit; no fixed whole-job deadline may reject a healthy job solely because the selected output is long.
- Closing the browser does not corrupt project JSON. A user cancellation request is durable, takes effect after the current bounded unit, preserves validated work, and produces a retryable operation.
- Restarting the local server makes existing projects accessible by ID; no project-list dashboard is required.
- A Phase Two failure preserves the parent revision, saved notes, validated ledger entries, and current source. It never destroys prior previews or reruns a remote request merely because the page reloads.

## Security Boundaries

- Bind to `127.0.0.1` by default.
- Reject path traversal and never accept arbitrary media-serving paths.
- Generate internal IDs; do not use user filenames as directories.
- Enforce a configurable upload-size ceiling with a conservative default of 2 GB.
- Never invoke subprocesses through `shell=True`.
- Escape subtitle content before writing ASS.
- Do not execute metadata or user-supplied strings.

## Required Test Seams

Keep these boundaries injectable so tests do not require an API call or full model run:

- Gemini selection client
- Gemini editorial-plan and grounded-social-package clients
- Gemini creative-director, Google Search citation extractor, and TTS clients
- typed local agent-tool registry and narrated-preview renderer
- Whisper transcriber
- subprocess runner
- clock/ID generator where deterministic output matters

This is not permission for a dependency-injection framework. Plain constructor or function parameters are sufficient.

## Implementation References

Use current official documentation when implementing the fixed contracts above:

- Gemini video input: <https://ai.google.dev/gemini-api/docs/video-understanding>
- Gemini File API and deletion: <https://ai.google.dev/gemini-api/docs/files>
- Gemini structured output: <https://ai.google.dev/gemini-api/docs/structured-output>
- Gemini Google Search grounding: <https://ai.google.dev/gemini-api/docs/google-search>
- Gemini Function Calling and tool combinations: <https://ai.google.dev/gemini-api/docs/function-calling> and <https://ai.google.dev/gemini-api/docs/tool-combination>
- Gemini thinking: <https://ai.google.dev/gemini-api/docs/thinking>
- Gemini natural TTS: <https://ai.google.dev/gemini-api/docs/speech-generation>
- Remotion agent-oriented composition guidance (Phase 10B research only): <https://www.remotion.dev/docs/ai/skills>
- faster-whisper: <https://github.com/SYSTRAN/faster-whisper>
- FFmpeg: <https://ffmpeg.org/documentation.html>
- PySceneDetect: <https://www.scenedetect.com/docs/latest/>

External documentation may change. Do not treat a new vendor feature as permission to change `SCOPE.md`.
