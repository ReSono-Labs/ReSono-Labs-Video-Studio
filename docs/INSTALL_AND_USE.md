# Install and Use ReSono Labs Video Studio

This guide starts from a clean Linux checkout. The application runs locally in one Python process and opens in an ordinary browser.

## 1. Install system requirements

You need:

- Git
- Python 3.11 and its `venv` module
- FFmpeg and ffprobe
- internet access for Python packages, the first faster-whisper model download, and user-triggered Gemini actions
- a Gemini API key

Package names differ by Linux distribution. On Debian or Ubuntu, the system packages are typically:

```bash
sudo apt update
sudo apt install git python3.11 python3.11-venv ffmpeg
```

Verify the important executables:

```bash
python3.11 --version
ffmpeg -version
ffprobe -version
```

## 2. Get the code

```bash
git clone https://github.com/ReSono-Labs/ReSono-Labs-Video-Studio.git
cd ReSono-Labs-Video-Studio
```

When working from a downloaded ZIP, extract it and open a terminal in the extracted project directory instead.

### Update an existing checkout

Stop the running server, open a terminal in the project directory, and run:

```bash
git status --short
git pull --ff-only origin main
./run.sh
```

Git downloads the changed repository objects; it does not require another complete clone. The startup script reuses the virtual environment and reapplies `requirements.txt`.

The private `.env`, `work/`, `outputs/`, and `.venv/` directories are ignored and remain in place. Existing projects and media do not need to be re-imported. Back up `work/` and `outputs/` separately when they matter because Git does not protect runtime data.

If `git status --short` reports local code/document changes, preserve or commit them before pulling. A ZIP installation cannot receive an incremental Git update: download the new ZIP and copy `.env`, `work/`, and `outputs/` into the new extracted directory while the server is stopped.

## 3. Add the Gemini API key

Create a private local environment file from the safe example:

```bash
cp .env.example .env
chmod 600 .env
```

Edit `.env` so it contains one line:

```text
GEMINI_API_KEY=your-real-key-here
```

Do not add quotes or spaces around the value. Do not paste the key into source code, a prompt, an issue, a screenshot, or documentation.

You can create and manage a key in [Google AI Studio](https://aistudio.google.com/apikey). Usage and quota appear under the Google project attached to that exact key. If the application reports a quota problem but the dashboard looks empty, verify that the key in `.env` belongs to the same Google project you are inspecting.

The key is optional at server startup. Without it, the local page can open and local files can be selected, but planning, Gemini analysis, narration, research, and AI critique actions will fail with a clear credential message.

## 4. Start the application

```bash
./run.sh
```

On first run, the script:

1. creates `.venv/`;
2. installs the pinned Python dependencies;
3. verifies FFmpeg and ffprobe; and
4. starts the application at `http://127.0.0.1:8765`.

Open that address in a browser. Keep the terminal open while using the application. Press `Ctrl+C` in that terminal to stop it.

`run.sh` reads only `GEMINI_API_KEY` from `.env`. Other supported settings, including model overrides, must be exported in the shell before `./run.sh`; see [Gemini and TTS configuration](GEMINI_AND_TTS.md).

## 5. Use the four-stage workflow

### Projects

Choose `New video`, select one MP4, MOV, or MKV, and optionally describe what the result should accomplish. The source must have a positive duration, be readable by FFmpeg, and be no longer than 30 minutes. There is no minimum duration.

`Prepare this video` copies and validates the source locally. It does not call Gemini.

### 1. Plan

Talk with Gemini about the audience and desired outcome. The conversation is saved locally. You can say “I don't know” and ask for a recommendation. Planning is guidance, not a gate.

`Analyze source video` runs the local speech check, creates a reduced analysis copy, and then explicitly sends that proxy and the saved strategy to Gemini for source-specific moment selection.

### 2. Select moments

Review the suggested raw excerpts one at a time:

- `Select this moment` keeps it for draft creation.
- `Skip this moment` rejects it.
- `Decide later` leaves it pending.
- The optional timing disclosure can adjust and regenerate only that source preview.

Continue after selecting at least one moment.

The current release accepts selected/revised moments of any finite positive contiguous duration inside the source. Timed narration uses variable semantic speech/silence intervals, long evidence is divided into complete ordered windows, and local media work uses bounded duration-scaled limits. Deterministic validation and the real continuous 65.28-second acceptance run pass. Source intake accepts any positive duration through 30 minutes.

### 3. Create drafts

Give all selected moments one shared direction. In Assisted mode, choose whether to add narration and on-screen text. Advanced mode reveals narration emphasis, text direction, voice, delivery, current-web research, and per-moment overrides.

`Create video drafts` saves the direction and processes unfinished moments sequentially. Closing or refreshing the browser does not make the browser the job owner; the local server and project JSON hold the queue.

While a long operation is running, `Stop after this step` saves a cooperative cancellation request. The current bounded local/provider unit finishes safely; completed artifacts are retained and the operation becomes retryable.

### 4. Review and export

Each generated video has its own result card and status. Open a draft to review its exact script, audio, rendered video, timing, and any saved quality result.

- `Request changes` reveals bounded correction tools. Narration/text feedback can create a new narrated draft; supported source-range/visual feedback can create a separate visual revision. Opening the tools or saving a note does not call Gemini.
- `Run one screenshot review` makes one Gemini visual critique and does not change the video.
- `Approve and make full-quality video` creates the 1080×1920 local output.
- `Download finished video` appears after export.

Nothing is posted automatically.

## Local data

Private runtime data stays in:

```text
work/<project-id>/
outputs/<project-id>/
```

That includes sources, transcripts, project JSON, screenshots, narration audio, previews, and exports. Both directories are ignored by Git. Back them up separately if they matter; they are not cloud storage.

Gemini receives data only for disclosed user-triggered actions. Initial selection uploads a reduced analysis video. Narrated-draft planning uses bounded direct-video evidence, with complete ordered windows for longer clips. TTS sends the exact narration text. Optional current-web research and screenshot critique run only when selected.

## Run tests

```bash
./.venv/bin/python -m compileall -q src tests
node --check src/resono_clipper/static/app.js
./.venv/bin/pytest -q
```

## Troubleshooting

### FFmpeg or ffprobe was not found

Install the FFmpeg system package, verify both commands work, and restart `./run.sh`.

### Port 8765 is already in use

Stop the earlier process or start this run on another local port:

```bash
RESONO_PORT=8766 ./run.sh
```

Then open `http://127.0.0.1:8766`.

### Gemini says the API key is missing

Confirm `.env` is in the repository root, contains exactly the `GEMINI_API_KEY=...` line, and is readable by the user running `./run.sh`. Restart the server after changing it.

### Gemini reports quota or rate limits

Check the quota and billing for the Google project attached to the exact configured key. Wait for the reported retry period or use an appropriate key/project. Repeatedly clicking the action does not bypass provider limits.

### A model change has no effect

Environment settings are read when the server starts. Stop and restart the process after exporting a different model ID.

### First transcription is slow

The configured faster-whisper model may be downloading or initializing. This happens locally and can take significant time on CPU.
