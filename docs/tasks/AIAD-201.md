# AIAD-201: Add the sync overview API with status, last run, duration, counts and errors per connector

**Story:** AIAD-70 · **Requirement IDs:** REQ-058, REQ-007, REQ-011 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-138
**Branch:** `feat/AIAD-201-sync-overview-api` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`GET /api/admin/connectors` adds status, last run time, duration, record counts per entity, request budget and last error per connector; `GET /api/admin/sync-runs?source=&limit=` lists recent runs.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/sync_overview.py`
  - `backend/tests/admin/test_sync_overview.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-058`, `### REQ-007`, `### REQ-011`).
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
- [ ] Given a failed run, when the overview loads, then the connector shows the error message without secrets (REQ-058).
- [ ] Given a connector, when its history is requested, then recent runs return with results.
- [ ] Tests: Integration tests; names contain REQ-058. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-058")`, or `REQ-058` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_sync_overview.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-201 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
