# AIAD-151: Add the inactive employee, team lead and client RLS policies and prove they stay inactive

**Story:** AIAD-66 · **Requirement IDs:** REQ-054, REQ-066 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — RLS policies over personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-140, AIAD-266, AIAD-120
**Scope note (MOCO scope, Management 2026-11-30):** The dependency on the parked AIAD-141 is replaced by AIAD-140 (done) and AIAD-266 (MOCO time entries with ID-and-name project rows). The `client_id` policy covers the invoice and planned billing tables only when they exist (they are parked with AIAD-141 and the MOCO areas that are off); do not create them here. MOCO project rows from time entries have no `client_id`, so a client-scoped test user sees no MOCO time entries through them; test the client scope on the tables that carry `client_id` today.
**Branch:** `feat/AIAD-151-inactive-role-policies` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
Review finding 6 (PR #5), own task. Policies for `employee` (`person_id = app.person_id`), `team_lead` (`team_id = ANY(app.team_ids)`) and `client` (`client_id = ANY(app.client_ids)`) exist on the business tables that the curated views read, and three controls keep the roles inactive in v1.

## Context
- Files to change or add:
  - `backend/migrations/versions/0014_inactive_role_policies.py`
  - `backend/src/aiad/auth/roles.py` (role enum)
  - `backend/tests/isolation/test_inactive_roles.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-054`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- How they stay inactive: (1) the CHECK constraint on `app.tenant_group_map.role` allows only `management` and `admin`, so no Entra group can map to them; (2) the API role enum and `tenant_session()` reject these role names from any source other than the test fixture; (3) the frontend has no route or page for them.
- Settings `app.person_id`, `app.team_ids`, `app.client_ids` are set only by the tenancy context; production code never sets them in v1.
- The policies are permissive OR-ed with the Management policy; they must not widen Management or Admin access.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given synthetic test users for employee, team lead and client (set directly in the DB test fixture), when they query every curated view, then each sees only rows inside its scope (REQ-054).
- [ ] Given an attempt to insert `role = 'employee'` into `tenant_group_map`, when it runs, then the CHECK constraint rejects it.
- [ ] Given the frontend route table, when the test lists routes, then no route exists for these roles.
- [ ] Given Admin-only and Management users, when the isolation suite runs again, then their row counts are unchanged by the new policies.
- [ ] Tests: Integration tests in the isolation suite plus one frontend route test; names contain REQ-054. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-054")`, or `REQ-054` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/isolation/test_inactive_roles.py tests/isolation`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-151 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
