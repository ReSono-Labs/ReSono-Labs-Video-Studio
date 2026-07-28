# Mandatory Build Instructions

These instructions apply to every file and every future task in this repository.

## Absolute Rule: No Drift

There must never be scope drift.

Do not add features, services, frameworks, abstractions, infrastructure, screens, settings, or dependencies merely because they might be useful later. Build only what [SCOPE.md](SCOPE.md) requires and only in the order defined by [BUILD_PLAN.md](BUILD_PLAN.md).

If a proposed action is not clearly required by `SCOPE.md`, stop. Record it as a possible future idea in `PROGRESS.md` without implementing it. A scope change requires explicit user approval and an update to `SCOPE.md` before implementation.

## Core Product Guard: The AI Workflow Is Mandatory

Video intake is only a prerequisite. It is not the product.

The required product workflow is: local intake → local speech check and, when speech exists, word-timestamp transcription → Gemini multimodal clip selection → deterministic boundary correction (word-based when available, visual-timestamp validation otherwise) → scene-aware framing → preview → human review and approval → optional human-guided editorial revision from bounded source context → approved full-resolution export and optional manual-posting drafts.

Do not extend intake, storage, configuration, or the initial page after its phase exit checks pass. The next implementation work must proceed directly to the AI workflow phases in `BUILD_PLAN.md`. Never describe an intake-only build as an AI clip-generation tool.

## Required Reading Order

At the beginning of every implementation session, read these documents completely in this order:

1. `GROUNDING-BASELINE.md`
2. `AGENTS.md`
3. `SCOPE.md`
4. `BUILD_PLAN.md`
5. `TECHNICAL_SPEC.md`
6. `EDITORIAL_PHASE_TWO.md`
7. `ACCEPTANCE.md`
8. `PROGRESS.md`

Do not begin implementation until that reading is complete.

## Mandatory Phase Context Protocol

Before starting a phase:

1. Read `GROUNDING-BASELINE.md` again.
2. Read `SCOPE.md` again.
3. Read the active phase and every earlier phase in `BUILD_PLAN.md`.
4. For Phases 7–11, reread `EDITORIAL_PHASE_TWO.md` completely; for every phase, reread it when the active subtask can affect editorial review, captions/overlays, audio, research, post drafts, or the revision ledger.
5. Read the completion notes, evidence, decisions, and context-recheck entries for every earlier phase in `PROGRESS.md`.
6. Identify the exact unchecked subtask being performed.
7. Confirm that the subtask is in scope, complies with the approved grounding baseline, and does not violate a non-goal.

After finishing a phase:

1. Run the phase exit checks from `BUILD_PLAN.md`.
2. Record commands, test results, and material decisions in `PROGRESS.md`.
3. Read `GROUNDING-BASELINE.md` again.
4. Read `SCOPE.md` again.
5. Go back through the active phase and every prior phase in `BUILD_PLAN.md`.
6. Reread `EDITORIAL_PHASE_TWO.md` when the active phase is 7–11 or touched editorial behavior.
7. Go back through the completion evidence for every prior phase in `PROGRESS.md`.
8. Compare the implemented repository against the approved grounding baseline, goal, in-scope list, non-goals, and simplicity constraints.
9. Record the completed Context Recheck in `PROGRESS.md`.

The next phase must not start until this phase gate is complete.

## User-Approved Deferred External Integration Gate

The only permitted exception to the sequential phase rule is a user-approved deferral of a real external integration test when the implementation and deterministic fake-client tests are complete but the required credential or external-call approval is intentionally postponed.

When this exception is used:

1. Record the user's approval, exact deferred test, and reason in `PROGRESS.md`.
2. Keep the deferred phase visibly marked `Implementation complete — external validation pending`; never call it fully complete or claim the product has verified AI selection.
3. The next phase may use only strictly validated test fixtures through the existing test seam. It must not add a fixed timestamp selector or claim those fixtures came from Gemini.
4. The real integration test and the complete real-source acceptance chain remain mandatory before Phase 6 can pass or the product can be accepted.
5. This exception does not change `SCOPE.md`, privacy requirements, non-goals, or the mandatory AI workflow.

No other skipped phase gate is allowed without an explicit user-approved document change.

## Implementation Rules

- This is a personal, local application for one user.
- Use one Python application process and one local web page.
- Use vanilla HTML, CSS, and JavaScript. Do not add React or another frontend framework.
- Use local JSON project files. Do not add a database.
- Do not add Redis, Celery, a message broker, Docker, cloud storage, user accounts, authentication, billing, analytics dashboards, MCP, or social publishing.
- Process one analysis or render job at a time.
- Preserve source videos. Never alter or overwrite an original.
- Keep API keys in environment variables. Never write secrets into project files or logs.
- Prefer direct, readable functions over framework layers and speculative abstractions.
- Add only dependencies named in `TECHNICAL_SPEC.md`. A new dependency requires a documented reason and explicit user approval.
- Do not implement a full video-editor timeline.
- Do not allow Gemini, an MCP client, or a prompt to execute local commands. Gemini may return only the strict, documented JSON contracts; local validation and FFmpeg remain the sole execution path.
- Do not treat remote Gemini files, chat state, or grounding results as durable memory. The local project and revision ledger are the only durable record.
- Do not claim to predict virality. Use the defined explainable scoring rubric.
- Do not continue into a later phase to make an earlier phase look more complete.
- Do not mark work complete without the evidence required by `ACCEPTANCE.md`.

## Documentation-Only Starting State

The initial repository contains build documents only. Application implementation begins only after the user explicitly authorizes it.
