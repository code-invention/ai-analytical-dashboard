# AIAD-132: Sync MOCO people, contracts, absences and time entries

**Story:** AIAD-15 · **Requirement IDs:** REQ-003, REQ-077, REQ-007, REQ-008 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Personal data (people, absences, hours). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-130, AIAD-117
**Branch:** `feat/AIAD-132-moco-people-time` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The MOCO connector implements the contract for users (name, email, team, active), employment contracts (target hours), absences (dates + "absent" only) and time entries (date, hours, billable, project, task, person), with backfill and incremental, mapping into `core`.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/moco/connector.py`, `moco/mapping.py`
  - `backend/tests/connectors/moco/test_people_time.py`, `backend/tests/connectors/moco/fixtures/*.json` (synthetic)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-003`, `### REQ-077`, `### REQ-007`, `### REQ-008`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Tech Lead decision (2026-11-26): the code and tests use synthetic fixtures only, so this task does not wait for AIAD-102. The first real sync on Dev needs the AIAD-102 credentials.
- Never store absence type, IBAN, birthday, home address, salary or time entry descriptions (REQ-003, REQ-077).
- Synthetic fixtures only (REQ-078).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a synthetic MOCO payload with IBAN, birthday, address, salary, absence type and description, when the sync runs, then none appears in `raw`, `core` or the logs (REQ-003, REQ-077).
- [ ] Given an absence, when synced, then `core.absence` stores only person, dates and "absent".
- [ ] Tests: Integration tests with recorded synthetic responses and the GET-only recorder; names contain REQ-003, REQ-077. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-003")`, or `REQ-003` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco/test_people_time.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-132 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
