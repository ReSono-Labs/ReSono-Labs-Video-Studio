# Gemini Models, Voices, and TTS

The application uses three model settings for different jobs. They are process-level settings, not per-project switches.

| Setting | Default | Job |
|---|---|---|
| `RESONO_GEMINI_MODEL` | `gemini-3.6-flash` | Multimodal source-video clip selection and bounded editorial revision plans |
| `RESONO_GEMINI_DIRECTOR_MODEL` | same as `RESONO_GEMINI_MODEL` | Planning/URL/Search guidance, bounded direct-video narration direction/verification, and optional screenshot critique |
| `RESONO_GEMINI_TTS_MODEL` | `gemini-3.1-flash-tts-preview` | Audio-only text-to-speech generation |

The defaults match the API behavior implemented and tested in this repository as of 2026-07-27. Provider model availability, pricing, and preview status can change.

## Change a model

Export model IDs in the same terminal before starting the server:

```bash
export RESONO_GEMINI_MODEL=gemini-3.6-flash
export RESONO_GEMINI_DIRECTOR_MODEL=gemini-3.6-flash
export RESONO_GEMINI_TTS_MODEL=gemini-3.1-flash-tts-preview
./run.sh
```

`run.sh` deliberately reads only the API key from `.env`; model overrides come from the shell environment. Restart the server after any change. Existing local analysis and drafts are not silently regenerated.

## Requirements for the main video model

`RESONO_GEMINI_MODEL` must be a Gemini model that:

- accepts video input through the Gemini API;
- works with uploaded File API media;
- supports the Interactions API used by this project;
- can return the strict structured data required by local validation; and
- is available to the Google project attached to the configured key.

The current official [Gemini video-understanding guide](https://ai.google.dev/gemini-api/docs/video-understanding) uses `gemini-3.6-flash` for video input. Check that guide and the [Gemini model list](https://ai.google.dev/gemini-api/docs/models) before substituting another model.

Do not use these as the main analysis model:

- a TTS model, which accepts text and returns audio;
- an image-generation model;
- Veo or another video-generation model;
- a Live API voice model; or
- a text-only model that cannot inspect uploaded video.

“Video generation” and “video understanding” are different capabilities. This application needs video understanding for source selection; it does not ask Gemini to synthesize the source video.

## Requirements for the director model

`RESONO_GEMINI_DIRECTOR_MODEL` receives bounded source video for narration planning and factual verification, representative rendered screenshots for optional visual critique, and strict local context for planning/research guidance. It must support video and image input, File API media, structured output, the Interactions API, and the thinking configuration used by the application. It does not need to be a TTS model.

Leaving it unset is safest: it follows the validated main model.

## Requirements for the TTS model

`RESONO_GEMINI_TTS_MODEL` must be a Gemini model with audio-output TTS support. It is never used for video understanding or clip selection.

The current implementation expects the Interactions API audio response used by `gemini-3.1-flash-tts-preview`. Confirm alternatives against Google's [TTS documentation](https://ai.google.dev/gemini-api/docs/speech-generation) before changing it.

## TTS controls that exist

Narration is optional and user-triggered. In Step 3:

- `Add narration` enables or disables the narration layer.
- `Add on-screen text` separately controls the timed text treatment.
- Assisted mode uses the bounded defaults.
- Advanced mode exposes narration emphasis, text direction, voice, delivery, current-web research, and an optional per-source-moment override.

The allow-listed voices are:

| UI label | Gemini voice |
|---|---|
| Clear and confident | `Kore` |
| Warm and conversational | `Aoede` |
| Energetic and direct | `Charon` |

The allow-listed delivery styles are:

- `clear_confident`
- `warm_conversational`
- `energetic_expert`

Voice and delivery are related but different. The voice selects a built-in speaker. Delivery gives Gemini bounded direction about pacing, tone, and emphasis.

The currently committed backend:

- requires a variable complete semantic timeline of speech and explicit, visually justified intentional silence;
- plans against bounded direct-video evidence and separately verifies each speech claim against the relevant video window before TTS;
- validates every interval before TTS and rejects any overlap or uncovered time;
- ends each speech/caption interval at its measured PCM endpoint and records any remaining verified visual time as explicit caption-free quiet;
- makes at most one initial TTS request per exact speech segment;
- caches unchanged exact Gemini PCM inside the active draft;
- never time-stretches the returned Gemini voice or the source video;
- scales the request allowance by validated speech work units instead of a fixed draft total;
- stores at most eight saved voice drafts per revision;
- creates a local 24 kHz WAV and review video;
- never clones, uploads, or imitates a voice;
- never adds generated music; and
- requires a separate human approval before full-resolution export.

The exact script, voice, delivery, audio, timing, and rendered draft remain visible for review.

## Duration-agnostic narration correction

The owner-approved `GB-DA-001-v0.2` contract now controls new narration drafts. Gemini remains the only synthetic voice, and narration is a variable candidate-relative sequence of source-evidenced semantic speech and explicit intentional silence. Each Gemini TTS request stays bounded; the number of initial requests scales with the validated speech segments instead of imposing an eight-request/four-beat final-output cap.

Local code measures decoded PCM and audible bounds before scheduling. The existing Faster Whisper dependency may validate exact generated-audio word alignment for `word_sequence` captions; it does not generate or alter the voice. When alignment is unavailable, the renderer must use truthful measured phrase timing or reject word choreography, never invent evenly divided word timestamps.

Visual evidence and editorial context are supplied through bounded ordered windows whose validated union covers the complete selected interval. The deterministic short/65-second/greater-than-120-second/scaling tests and the owner-authorized real continuous 65.28-second Gemini/TTS run pass. Human review remains required for subjective quality and before full-resolution export.

## Add or change a voice in code

The UI intentionally exposes only three tested voices even though Gemini may offer more built-in voices. Expanding the list is a code change, not an environment setting.

A safe change must update and keep consistent:

1. `NarrationVoice` in `src/resono_clipper/models.py`;
2. the voice selector in `src/resono_clipper/static/index.html`;
3. the user-facing label mapping in `src/resono_clipper/static/app.js`;
4. narration validators and request schemas; and
5. narration/API tests.

Do not accept arbitrary provider voice IDs from browser input. Do not add uploaded voices, cloning, or impersonation without an explicit scope and safety change.

## Verify a model change

Use a disposable project and run:

```bash
./.venv/bin/pytest -q
```

Then verify one real action appropriate to the changed model:

- main model: analyze one real source and confirm source-specific candidates;
- director model: create one direct-video-grounded draft plan and confirm its saved claim-verification audit;
- TTS model: create one narration draft and confirm playable local WAV/video.

Check the saved safe model identifier and provider dashboard. Never record the key, raw provider response, or private source media in Git.
