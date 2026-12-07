# AIAD-394: Fix the PR #261 review findings: thread lock release, engine disposal and the tenant scope of a test

**Story:** AIAD-55 · **Requirement IDs:** REQ-040, REQ-055 · **Labels:** backend · **Estimate:** M · **Sprint:** not planned (rank 4070)
**Risk:** risk:medium — Concurrency in the chat stream and the worker start-up. No auth, no migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-394-pr-261-review-findings` off `development` · **Approx. changed lines:** 200
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
The thread lock of a chat turn is always released, never released while the turn still runs, the worker disposes its engines on a failed start, and the approval resume test cleans up only its own tenant.

## Context
- Findings from the review of PR #261 (AIAD-312, done), Tech Lead 2026-12-07 via the main session:
- 1. `backend/src/aiad/api/chat.py:246`: the thread lock is not released if the commit of the request session fails before the response starts. Release it in that path.
- 2. `backend/src/aiad/api/chat.py:278`: on a client disconnect during backpressure, the `BackgroundTask` can release the lock while `pump()` still runs the turn. Close the body generator first, then release the lock.
- 3. `backend/src/aiad/worker.py:84`: the engines are not disposed if the start-up fails before the `try`. Move the creation into the guarded block or dispose in every path.
- 4. `docs/architecture.md:79` said "30 s deadline": fixed in the planning PR of 2026-12-07 (now `AI_ANSWER_TIMEOUT_SECONDS`). Check it; change nothing if it is right.
- 5. `backend/tests/api/test_approval_resume.py:105`: the job delete hits every tenant. Scope it to the tenant of the test.
- Also noted by the review: `docs/architecture.md` §6 describes an api fair-share limiter that does not exist in code (REQ-081). The planning PR added the note "Not built yet"; building it is not part of this task.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-040`, `### REQ-055`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Each fix gets a test that fails before the fix (1, 2, 3, 5).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The fair-share limiter (REQ-081).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a failing session commit before the response starts, then the lock is free afterwards (REQ-040).
- [ ] Given a disconnect during backpressure, then the lock is released only after the turn ends (REQ-040).
- [ ] Given a start-up failure before the `try`, then both engines are disposed.
- [ ] Given the resume test, then it deletes jobs of its own tenant only.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-040")`, or `REQ-040` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat.py tests/api/test_approval_resume.py tests/test_worker.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-394 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
