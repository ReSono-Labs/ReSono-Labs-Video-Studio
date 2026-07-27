# Build on ReSono with a Coding Model

This repository is designed to be understandable without private conversation history. A coding model should receive the repository—not the user's `.env`, videos, transcripts, local projects, or generated outputs.

## Safest ways to share the code

After the repository is public, give the coding model the GitHub repository URL and the exact task.

For a model that accepts uploaded files, create a ZIP from a clean clone or include only files Git would track. Never attach:

```text
.env
.venv/
work/
outputs/
__pycache__/
.pytest_cache/
*.log
uploaded or rendered media
```

If a model needs a reproduction case, create a synthetic or licensed fixture. Do not send a private source video or real project JSON by default.

## License boundary

The project uses the [PolyForm Noncommercial License 1.0.0](../LICENSE). Community members may inspect, use, change, and distribute the software only for purposes permitted by that license. Commercial use requires separate permission from the repository owner.

Keep `LICENSE` and `THIRD_PARTY_NOTICES.md` with redistributed copies. The bundled MediaPipe detector has separate Apache License 2.0 terms. A coding model must not remove or weaken either notice.

## Required reading order

Ask the coding model to read these files completely before changing code:

1. `AGENTS.md`
2. `SCOPE.md`
3. `BUILD_PLAN.md`
4. `TECHNICAL_SPEC.md`
5. `EDITORIAL_PHASE_TWO.md`
6. `ACCEPTANCE.md`
7. `PROGRESS.md`

`AGENTS.md` is the repository instruction file. It requires a scope check, ordered phase work, tests, progress evidence, and a post-change no-drift review.

## Prompt template

Use a prompt like this:

```text
Work in this repository and follow AGENTS.md exactly.

Task:
<describe one concrete change>

Before editing:
1. Read the required repository documents in their stated order.
2. Identify the exact BUILD_PLAN phase/subtask that authorizes this.
3. Confirm it is in SCOPE.md and does not violate a non-goal.
4. If it is a scope change, update SCOPE.md first and stop if my approval is ambiguous.

Constraints:
- Preserve the one-process FastAPI and vanilla HTML/CSS/JavaScript architecture.
- Do not expose or read .env, work/, outputs/, private media, or real project data.
- Do not change Gemini contracts, TTS, FFmpeg, or approval behavior unless the task explicitly requires it.
- Do not add dependencies or infrastructure without explicit approval.
- Do not stage, commit, push, or publish unless I explicitly request it.

Finish by running the proportional tests, recording evidence in PROGRESS.md,
performing the required Context Recheck, and summarizing exactly what changed.
```

Give the model one bounded task at a time. “Improve everything” is likely to cause drift; name the page, behavior, defect, and intended outcome.

## Normal development loop

1. Create a branch in your own clone.
2. Start from a clean `git status`.
3. Ask for a read-only diagnosis when you do not yet want changes.
4. Review the proposed scope and affected files.
5. Let the model implement only the approved task.
6. Run:

   ```bash
   ./.venv/bin/python -m compileall -q src tests
   node --check src/resono_clipper/static/app.js
   ./.venv/bin/pytest -q
   ```

7. Review `git diff` yourself.
8. Test the affected browser flow with disposable data.
9. Check that `.env`, `work/`, `outputs/`, media, and caches remain untracked.
10. Commit only after the diff and prospective file list are understood.

## Architecture boundaries a model must preserve

- One local FastAPI process
- One vanilla browser page
- Local JSON project state, not a database
- One analysis/render operation at a time
- Original source preservation
- Gemini returns strict bounded decisions; local validators and FFmpeg execute them
- No arbitrary Gemini shell/filesystem/desktop access
- No social login or automatic publishing
- No React, worker queue, Docker requirement, hosted service, or speculative infrastructure
- Human approval before final full-resolution output

Read `TECHNICAL_SPEC.md` for routes, state contracts, data flow, model settings, renderer rules, and security boundaries.

## Making a scope change

Building on the base is allowed, but do it deliberately. A scope change requires:

1. explicit owner approval;
2. `SCOPE.md` updated first;
3. affected `BUILD_PLAN.md`, `TECHNICAL_SPEC.md`, and `ACCEPTANCE.md` updates;
4. a `PROGRESS.md` record explaining the old scope, new scope, reason, and evidence; and
5. tests and a no-drift Context Recheck.

This process prevents a coding model from quietly adding an unrelated framework, service, screen, or provider capability.

## Secret and private-data rules

- Use `.env.example` for variable names and placeholders only.
- Never ask a coding model to print, inspect, copy, commit, or quote `.env`.
- Redact keys, cloud-project identifiers, local project IDs, source filenames, hashes, transcripts, prompts, and private URLs from issues and chat.
- Assume coding-model file uploads may leave the local machine according to that provider's terms.
- Rotate a key if it was pasted into a prompt, issue, commit, or screenshot.

## What to include in a bug report

Include:

- the application stage and visible error;
- the safe model identifier;
- the operating system, Python version, and FFmpeg version;
- exact reproduction steps using non-private data;
- sanitized logs with credentials, paths, prompts, source content, and provider payloads removed; and
- the smallest relevant diff.

Do not include the real `.env`, source video, transcript, project JSON, narration script, private screenshots, or generated output unless you have deliberately reviewed and approved that disclosure.
