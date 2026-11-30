# AIAD-138: Schedule hourly incremental syncs from the last successful cursor

**Story:** AIAD-20 · **Requirement IDs:** REQ-008, REQ-075, REQ-015 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-137
**Branch:** `feat/AIAD-138-hourly-incremental` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)
**Scope note (Tech Lead 2026-11-30, review option b):** "from the last successful cursor" here means the last committed page cursor of a failed run. The `since` value from the last successful run moves to AIAD-269, and the worker registration to AIAD-270.

## Goal
The scheduler queues one high-lane incremental job per enabled connector every `SYNC_POLL_INTERVAL_MINUTES` after its backfill finished; a failed run keeps the last successful cursor and records the failure.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/scheduler.py`, `sync/incremental.py`
  - `backend/tests/sync/test_incremental.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-008`, `### REQ-075`, `### REQ-015`).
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
- [ ] Given a finished backfill, when 60 minutes pass, then an incremental job runs from the saved cursor (REQ-008).
- [ ] Given a failed incremental run, when the next run starts, then it starts from the last successful cursor and the sync status shows the failure.
- [ ] Tests: Integration tests with a frozen clock; names contain REQ-008, REQ-075. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-008")`, or `REQ-008` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_incremental.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-138 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
