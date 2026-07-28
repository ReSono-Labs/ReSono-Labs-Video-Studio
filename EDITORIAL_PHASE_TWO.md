# Editorial Phase Two: Human-Guided Video Package

Status: Phase 7 local ledger foundation, Phase 8 local review workspace, and Phase 9 bounded editorial revision path are implemented. On 2026-07-23 the user explicitly authorized Phase 10A natural narration and the Phase 10B bounded creative-director loop. This document records that scope; it does not authorize unbounded machine control, music, voice cloning, publishing, or effects outside the named treatment library in `BUILD_PLAN.md`.

## Purpose

Phase One finds and renders candidate clips from one original video. Phase Two is the separate, user-gated editorial workflow that improves only the clips the user chooses. It applies independently to every supported local project; the current six-minute source is an acceptance run, not the only intended input.

It exists to answer these real review decisions without turning this project into a full editor:

- “This should begin a few seconds earlier.”
- “The second half does not match; end it here.”
- “The message is right, but the hook needs clearer on-screen text.”
- “This needs a better caption treatment and cleaner existing audio.”
- “Give me credible post drafts for these platforms and explain the current strategy.”

The user must be able to submit a clip for review, leave it alone, reject it, or return it for another bounded revision. AI never changes a source, publishes a post, or invents an unsaid spoken caption. An explicitly requested, user-reviewed AI narration is a distinct layer: it must be source-grounded, shown as an exact script, and never presented as words originally spoken in the clip.

## Research Conclusions

### What the best tools actually combine

Commercial short-video products combine several independent jobs rather than relying on one “video editing” model. OpusClip describes active-speaker detection, reframing, captions, and platform formats; Descript separately offers clip creation, captions, and audio improvement; Submagic exposes captions, B-roll, zooms, silence removal, audio cleanup, and templates. These are product capabilities, not evidence that any one model directly edits pixels. [OpusClip](https://www.opus.pro/blog/ai-podcast-clipping-goes-mainstream-video-creators) [Descript](https://help.descript.com/hc/en-us/articles/10601763396493-Get-started-with-Descript) [Submagic API](https://docs.submagic.co/api-reference/upload-project)

Open-source projects demonstrate the viable low-cost core—transcription or an LLM to identify a moment, then FFmpeg/OpenCV-style rendering and vertical reframing—but they do not by themselves supply a reliable personal editorial workflow. For example, [AI-Youtube-Shorts-Generator](https://github.com/SamurAIGPT/AI-Youtube-Shorts-Generator) combines AI highlight detection, transcription, framing, and rendering; [OpenShorts](https://github.com/mutonby/openshorts) likewise exposes local clip/reframe building blocks. The recurring gaps to avoid here are durable source-time revision history, user-anchored feedback, strict model-output validation, evidence for overlays/claims, bounded re-analysis, and acceptance-quality review. This project fills only those gaps required for one user; it does not try to reproduce every commercial effect or build a platform.

For this personal tool, the quality architecture is deliberately bounded:

```text
Gemini: source-aware creative direction, optional grounded research, and strict typed calls
            ↓
Local validators and tool registry: evidence, boundaries, duration, allowed operations, safety
            ↓
Local renderer: deterministic pixels, audio, narration mix, and MP4 files
            ↓
Human: sees the result and approves, rejects, or leaves timestamped notes
```

Gemini is not given the computer or a video-editor shell. It cannot locally invoke FFmpeg, alter the source, browse arbitrary local files, or decide unbounded changes. It can choose a named treatment and request an allow-listed local action through a schema-validated registry. The renderer is not the creative analyst. The application joins those roles through a small validated agent loop.

### Persistence and cost control

Gemini File API files are automatically deleted after 48 hours, and this project already requests immediate deletion. They cannot be the durable memory for revisions. The durable record is local JSON plus the original source hash. [Gemini Files API](https://ai.google.dev/gemini-api/docs/files)

For a change inside the candidate, upload reduced candidate context only. For a requested earlier/later boundary, derive original context around the requested change. Context longer than one provider unit is split into bounded ordered proxy windows whose validated union covers the complete requested interval; do not re-upload the whole original by default. A rerun weeks later reconstructs those windows locally from source timecodes, the source hash, current candidate version, and the saved notes.

Google Search grounding can return citations and search-query information, but it is a separate, chargeable action. It must run only when the user chooses current industry/trend research in the editorial brief. It must never promise views or claim knowledge of a platform algorithm. [Grounding with Google Search](https://ai.google.dev/gemini-api/docs/google-search)

Gemini video understanding can segment a video and refer to timestamps. Structured output is therefore suitable for a bounded edit-plan contract, while local code remains responsible for validation and rendering. [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding) [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)

### Transcription, captions, and audio

Word timestamps—not a generative summary—remain the source for spoken captions and clean word boundaries. The existing local faster-whisper route is the private baseline. If a later benchmark proves it insufficient on the user’s real speech, an optional high-accuracy transcription provider may be proposed separately with an explicit key/privacy/cost decision; it is not silently added here. Providers such as Deepgram document word times, punctuation, and diarization, but an external transcription service is not needed to plan Phase Two. [Deepgram utterances](https://developers.deepgram.com/docs/utterances)

For existing audio, the first quality step is deterministic cleanup and two-pass loudness normalization, not synthetic replacement. FFmpeg’s `loudnorm` supports file-based two-pass normalization. [FFmpeg audio filters](https://ffmpeg.org/ffmpeg-filters.html)

For a silent or no-speech screen recording, there are no spoken captions to create. The permitted alternatives are a clearly distinct, source-supported editorial overlay and an explicitly approved Gemini TTS narration draft. The narration uses an exact displayed script, a built-in voice, local WAV storage, and a separate review preview. Generated music, voice cloning, and impersonation remain out of scope.

## Phase Two User Experience

The existing local page enters Phase Two only after the user has completed focused Phase One review and presses `Continue to Phase 2` for one or more kept clips. It is not a dashboard, separate app, project history product, or drag-and-drop timeline. Phase Two must not appear as a competing set of controls beneath every Phase One candidate.

### 1. Editorial brief before submission

The user may save a brief once per project, then override it per candidate:

- audience and business goal
- selected platforms: TikTok, Instagram Reels, YouTube Shorts, LinkedIn, or another named platform
- brand voice and desired call to action
- approved claims, prohibited claims, required terms, and terms to avoid
- optional public website/reference URLs
- audio policy: keep/clean source audio, source audio only, no audio, or an optional natural narration draft
- whether to run web-grounded trend/industry research for this draft

There is no default to generated music, voice cloning, automatic posting, or unrestricted web research. A narration draft begins only from the explicit `Create AI voice draft` action.

### 2. Original-and-candidate review

For one selected candidate, the local page shows:

```text
Original source player                    Candidate/revision player
source timestamp                         candidate-relative + source timestamp
────────────────────────────────────────────────────────────────────────────
Saved timestamped notes                  Current revision plan and evidence
Resolve issues button                    Approve for final export / return to review
```

The original player and candidate player are ordinary local media players. The user pauses either player and creates a note. The app records both the source timestamp and, when applicable, candidate-relative timestamp so no meaning is lost when a boundary moves.

Supported note intent values are deliberately small:

- `start_earlier`
- `start_later`
- `end_earlier`
- `end_later`
- `remove_second_half`
- `keep_as_is`
- `clarify_hook`
- `caption_or_overlay`
- `audio_cleanup`
- `other` with a short free-text explanation

Notes are saved locally immediately. They can be edited, deleted, or marked ready. “Resolve issues” is disabled until the user explicitly submits one or more ready notes. Under the current Phase 7–8 exception it remains visibly disabled even for ready notes, because its next action would be the gated Phase 9 Gemini request. A completed revision remains reviewable; it never overwrites the prior version.

### 3. Bounded AI revision

On “Resolve issues,” the app chooses the smallest truthful context:

- A note only inside the candidate uses the current candidate proxy.
- A note asking to begin earlier or end later creates a local original-context proxy from `min(current start, referenced note source time) - 5 seconds` through `max(current end, referenced note source time) + 5 seconds`, clamped to the source duration.
- A note asking to remove the second half asks Gemini to select an earlier end; Phase Two does not stitch arbitrary discontinuous excerpts.

One original-context provider window may not exceed 120 seconds. If submitted notes require more context, the application creates ordered overlapping windows and validates their complete coverage rather than rejecting the output or silently uploading the full source. Gemini may choose only one finite positive contiguous final range contained in the union of the exact windows it received.

Gemini receives the proxy, current revision record, relevant transcript words when available, the editorial brief, and the selected notes. It returns a strict plan; it does not call local tools, return chain-of-thought, or issue unbounded instructions.

### 4. Human approval and distribution package

The local renderer builds a new preview only after validation. The user sees the revision version, changed boundaries, overlays/captions, and audio treatment before approval.

Only an approved editorial version can generate:

- a final 1080×1920 MP4
- selected-platform post drafts: hook, post copy, call to action, platform-specific title/description, and conservative hashtags
- a dated research note with citations when the user chose grounded research

The user copies the drafts and posts manually. No account connection, scheduling, or publication is part of this phase.

### 5. Natural narration draft

The local page offers a single plain-language action: `Create AI voice draft`. It is available for a selected Phase Two version and never runs merely because a clip was kept, a note was saved, or the page reloaded.

Before it runs, the disclosure states that Gemini receives bounded ordered context/frame windows covering the current selected clip, the local editorial brief, the selected notes, and—only if the user enabled it—Google Search grounding for current audience/platform guidance. The original source is not uploaded by default.

The director returns a strict candidate-relative semantic timeline: a variable sequence of exact spoken segments and explicit visually justified silence intervals, one delivery direction, a built-in Gemini voice, source evidence for claims, and any research citations. There is no fixed beat count or universal output-duration target. Local validation rejects unsupported claims, missing evidence, overlapping or uncovered intervals, mixed/unknown timebases, music, or voice cloning. Gemini TTS renders each bounded speech segment; local code records exact PCM and audible timing, optionally validates word alignment with the existing Faster Whisper dependency, and assembles one candidate-length WAV without changing Gemini's voice. The user can play the audio, read the script, view its evidence and measured timing, and reject it before it is mixed into a new narrated preview.

For a silent clip, narration is the only output audio. For a clip that has source audio, the existing source track is locally ducked under the narration. The product does not generate music. `Use this voice` is a separate approval that creates a new 1080×1920 output; it cannot overwrite the original candidate or a prior editorial version.

## Durable Local Revision Ledger

All durable context lives beneath the existing project directory:

```text
work/<project_id>/
  source.<extension>                 # unchanged, hash-verified original
  analysis.json                      # Phase One selection result
  transcript.json                    # word timestamps or explicit visual-only state
  editorial/
    brief.json                       # saved project brief
    revisions.json                   # append-only revision ledger
    research.json                    # optional dated/cited research records
    context/                         # temporary bounded context proxies; safe to remove after success
    previews/                        # versioned editorial previews
    subtitles/                       # versioned local ASS tracks
    narration/                       # versioned local WAVs, narrated previews, and draft JSON
    agent/                           # sanitized typed tool decisions; no provider thought state
```

`revisions.json` is the durable source of truth. It is append-only in meaning: a correction creates a new version that links to a parent; it never mutates the historical decision. It records no API key, provider thought content, or remote File API identifier.

Example shape:

```json
{
  "schema_version": 1,
  "source_sha256": "…",
  "histories": [
    {
      "candidate_id": "clip-01",
      "notes": [],
      "versions": [
        {
          "id": "clip-01-v1",
          "parent_id": null,
          "source_sha256": "…",
          "source_start": 168.0,
          "source_end": 208.0,
          "note_ids": [],
          "decision_summary": "Initial Gemini-selected candidate.",
          "evidence": [],
          "artifacts": {"preview_path": "previews/clip-01.mp4"}
        },
        {
          "id": "clip-01-v2",
          "parent_id": "clip-01-v1",
          "source_start": 164.5,
          "source_end": 197.0,
          "note_ids": ["note-03", "note-04"],
          "decision_summary": "Starts before the visible action and ends before the unrelated screen.",
          "evidence": [{"kind": "visual", "start": 164.5, "end": 197.0, "supports": "boundary"}],
          "usage": {"input_tokens": 0, "output_tokens": 0},
          "artifacts": {"context_proxy_path": "editorial/context/clip-01-v2.mp4", "preview_path": "editorial/previews/clip-01-v2.mp4"}
        }
      ]
    }
  ]
}
```

Exact provider usage is recorded only when the API response provides it. The application never fabricates a token estimate.

## Structured Gemini Contracts

### Editorial revision response

Gemini returns one of `approve_as_is`, `adjust_contiguous_range`, or `needs_user_clarification`.

```json
{
  "source_sha256": "the local source hash supplied in the request",
  "candidate_id": "clip-01",
  "version_id": "clip-01-v1",
  "context_start": 160.0,
  "context_end": 205.0,
  "plan": {
    "action": "adjust_contiguous_range",
    "source_start": 164.5,
    "source_end": 197.0,
    "decision_summary": "Short factual description of the change",
    "evidence": [
      {"kind": "transcript|visual", "start": 164.5, "end": 197.0, "supports": "boundary|overlay"}
    ],
    "overlay": {
      "text": "Optional source-supported hook",
      "start": 0.0,
      "end": 3.0,
      "evidence_index": 0
    },
    "caption_policy": "spoken_captions|none",
    "audio_policy": "clean_source_audio|preserve_source_audio|no_audio",
    "insufficient_reason": null
  }
}
```

Local code rejects a plan that:

- omits or changes the supplied source hash, candidate/version identity, or uploaded-context bounds
- is outside the uploaded context or original duration
- is not one finite positive contiguous range contained in the complete ordered context
- requests synthetic voice, music, B-roll, arbitrary effects, publication, or an unsupported layout
- adds a spoken caption to a visual-only source
- contains overlay/post language without evidence
- has missing/extra fields, invalid evidence ranges, or no explanation

### Social-package response

This is a separate user-triggered call after an approved editorial preview. It may use optional Google Search grounding only when the brief permits it. Saved reference URLs are user context; the application does not fetch or crawl them automatically. The response stores citations and date with the project.

```json
{
  "research_summary": "Optional cited, dated strategy summary",
  "claims": [{"text": "source-supported claim", "evidence": "local visual/transcript reference"}],
  "posts": [
    {
      "platform": "youtube_shorts",
      "title": "Draft title",
      "caption": "Draft post copy",
      "call_to_action": "Draft CTA",
      "hashtags": ["#example"],
      "thumbnail_text": "Optional short factual text",
      "citations": [{"title": "Source", "url": "https://example.com"}]
    }
  ],
  "limitations": ["No promise of views or algorithmic performance"]
}
```

## Fixed Quality Rules

1. A good revision is coherent, factual, and user-approved—not merely more animated.
2. Source captions come from local aligned words and remain verbatim. Generated-narration `word_sequence` captions require validated alignment of the exact Gemini audio; when alignment is unavailable, only a truthful measured phrase-level treatment is allowed. Gemini may request emphasis or placement only through the fixed renderer style.
3. Silent sources get no spoken captions. A short screen overlay must be clearly an editorial label, supported by source evidence, and reviewable.
4. Existing audio may be cleaned and normalized. An explicit, source-grounded Gemini TTS narration draft may be mixed after its script/audio preview is approved; generated music and voice cloning never enter Phase Two.
5. The primary screen-demo treatment preserves visible UI. It may use a safe fit/blur treatment and one fixed hook/CTA overlay; it does not crop away product content to imitate a talking-head clip.
6. Every revised preview has a versioned path. Earlier previews and the original remain available.
7. Research recommendations are advisory, dated, cited when web-grounded, and never described as a prediction of views.
8. The embedded app uses Gemini Function Calling plus a small typed local tool registry. An optional Gemini CLI MCP adapter may expose that same registry later; it never receives broader tools and is not required for the browser workflow.
9. `Review this draft once` is an observation-only screenshot critique. It saves one grade and lesson, then stops; it cannot trigger narration, a corrected draft, a render, export, publishing, or an automatic retry.
10. Provider window, image-count, retry, and timeout ceilings are bounded work-unit safeguards. They must paginate or scale to cover a complete output and never become a universal final-duration rule.

## Build Tasks and Gates

The detailed implementation sequence lives in `BUILD_PLAN.md` as Phases 7–12. Before each phase, reread `SCOPE.md`, every prior build phase, this document, and all prior completion records in `PROGRESS.md`. After each phase, run its tests, record evidence, then repeat the no-drift context recheck.

The documented 2026-07-23 user-approved exception first permitted the local Phase 7–8 foundation. Later explicit user instructions on the same date authorize Phase 9’s user-triggered bounded upload/versioned render and Phase 10A’s natural narration draft. Phase 10B/10C and Phases 11–12 remain independently gated. The document set must be re-reviewed before code begins.

## Explicit Non-Goals for This Phase

- A generic agent that controls the desktop, raw FFmpeg, arbitrary files, or social accounts through MCP or function calls
- Persistent remote Gemini files, remote chat memory, File Search storage, or a hosted database
- A multi-track editing timeline or arbitrary jump-cut composition
- Generative B-roll, stock search, generated music, voice cloning, avatar footage, or rewrite of a speaker’s claim
- Automatic publication, social login, or promised engagement/viral results
- Automatic web research without an explicit editorial-brief choice
