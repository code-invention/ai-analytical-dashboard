# AIAD-117: Create core tables for clients, projects, people, teams, contracts, absences, time and finance with RLS

**Story:** AIAD-28 · **Requirement IDs:** REQ-016, REQ-066, REQ-053, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Migration of tables with personal data and RLS policies. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-115
**Branch:** `feat/AIAD-117-core-tables-people-time` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`core.client`, `project`, `task`, `person`, `person_identity`, `team`, `team_member`, `employment_contract`, `absence` (dates + "absent" only), `time_entry`, `budget`, `invoice`, `planned_billing`, `internal_cost_rate` exist with `tenant_id NOT NULL`, ENABLE + FORCE RLS, the tenant + Management read policy and the `aiad_worker` write policies.

## Context
- Files to change or add:
  - `backend/migrations/versions/0003_core_people_time.py`
  - `backend/src/aiad/model/core.py`
  - `backend/src/aiad/model/policies.py` (helpers that emit the standard policies)
  - `backend/tests/db/test_core_policies.py`
- Interfaces to use or respect:
  - Columns: only fields from PRD §6 data inventory and architecture §3.1/§9; indexes on `(tenant_id, date|period, …)` for REQ-071.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-016`, `### REQ-066`, `### REQ-053`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- `internal_cost_rate`: Management-only read policy (REQ-053).
- Review finding 1 (PR #5): write policies for `aiad_worker` use separate `FOR INSERT`, `FOR UPDATE` and `FOR DELETE` policies with a tenant match, plus `FOR SELECT` only where the upsert needs it; no `FOR ALL` policy.
- No column for any never-store field (REQ-077).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an Admin-only context (`app.roles = 'admin'`), when it selects from any of these tables, then 0 rows return (REQ-053).
- [ ] Given `pg_policies` for these tables, when a test lists them, then no policy has `cmd = 'ALL'`.
- [ ] Tests: Integration tests per table; names contain REQ-016, REQ-053, REQ-066. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-016")`, or `REQ-016` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/db/test_core_policies.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-117 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
