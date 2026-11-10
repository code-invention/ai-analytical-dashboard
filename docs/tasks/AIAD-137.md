# AIAD-137: Run 24-month backfills on the low lane with checkpoint resume and the manual sync trigger

**Story:** AIAD-19 · **Requirement IDs:** REQ-007, REQ-012, REQ-011 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-128, AIAD-132
**Branch:** `feat/AIAD-137-backfill-resume` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
Enabling a connector or `POST /api/admin/connectors/{source}/sync` queues a 24-month backfill on the low lane; it checkpoints after each page in `app.sync_cursor`, resumes after restart without duplicates, prefers `BACKFILL_QUIET_HOURS`, and records counts per entity in `app.sync_run`.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/backfill.py`, `backend/src/aiad/admin/connectors.py` (trigger route)
  - `backend/tests/sync/test_backfill.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-007`, `### REQ-012`, `### REQ-011`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a backfill killed after page 3, when the worker restarts, then it resumes at page 4 and the row counts equal a clean run (REQ-007).
- [ ] Given a finished backfill, when the run row is read, then status is complete with counts per entity.
- [ ] Tests: Integration tests with a fake paged connector; names contain REQ-007. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-007")`, or `REQ-007` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_backfill.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-137 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
