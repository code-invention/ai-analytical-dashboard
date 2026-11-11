# AIAD-127: Define the connector contract, the allowlisted raw writer and the sync tables

**Story:** AIAD-13 · **Requirement IDs:** REQ-001, REQ-077, REQ-016 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Data migration and the gate for personal data entering the database. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-118
**Branch:** `feat/AIAD-127-connector-contract-raw-writer` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
A Python protocol `Connector` (`describe()`, `test_connection()`, `backfill(cursor)`, `incremental(cursor)`, `reconcile()`, `live_lookup(kind, ref)`), one `write_raw()` that drops every field outside the `describe()` allowlist, and tables `app.connector`, `app.sync_cursor`, `app.sync_run` (tenant, source, job type, start, end, counts, status, error) with RLS.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/contract.py`, `sync/raw_writer.py`, `sync/runs.py`
  - `backend/migrations/versions/0005_sync_tables.py`
  - `backend/tests/sync/test_contract.py`, `test_raw_writer.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-001`, `### REQ-077`, `### REQ-016`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Allowlist per entity is data in the connector module, reviewed against PRD §6 and architecture §9.
- Upsert keyed by (tenant, source, entity, source_id); payload hash skips unchanged rows.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a payload with a field outside the allowlist, when `write_raw()` stores it, then the stored JSON lacks that field (REQ-077).
- [ ] Given any connector run, when it ends with success or failure, then `app.sync_run` has one row with all fields (REQ-001).
- [ ] Given an entity not in `describe()`, when a connector writes it, then `write_raw()` raises.
- [ ] Tests: Unit and integration tests with a fake connector; names contain REQ-001, REQ-077. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-001")`, or `REQ-001` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_contract.py tests/sync/test_raw_writer.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-127 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
