# AIAD-124: Map Entra groups to tenant roles, add GET /api/me, tenant switch and the group-map CLI

**Story:** AIAD-64 · **Requirement IDs:** REQ-052, REQ-051 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Authorization. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-122
**Branch:** `feat/AIAD-124-roles-from-entra-groups` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
At each login the `groups` claim maps through `app.tenant_group_map` to (tenant, role); users with no AIAD group get "no access"; `GET /api/me` returns the user, tenants, roles and active tenant; `PUT /api/me/active-tenant` switches tenant and rotates the session ID; `aiad tenant-groups set <tenant> <role> <group-object-id>` (server CLI, owner role) maintains the map.

## Context
- Files to change or add:
  - `backend/src/aiad/auth/roles.py`, `backend/src/aiad/api/me.py`, `backend/src/aiad/cli.py`
  - `backend/tests/auth/test_roles.py`
- Interfaces to use or respect:
  - `GET /api/me`, `PUT /api/me/active-tenant` (docs/api/openapi.yaml)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-052`, `### REQ-051`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The Admin UI cannot change the group map (ADR-004).
- Roles are evaluated at each login only (REQ-052).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a member of "AIAD Management – Code Invention", when the user signs in, then `/api/me` shows Management in Code Invention only (REQ-052).
- [ ] Given a user in no AIAD group, when the user signs in, then `/api/me` returns `{"access":"none"}` and data APIs return 403.
- [ ] Given a user in two tenants, when the user switches tenant, then the old session ID is invalid and the new one has the new active tenant (REQ-051).
- [ ] Given a group removed in Entra, when the user signs in again, then the role is gone.
- [ ] Tests: Integration tests with a fake IdP and synthetic group IDs; names contain REQ-051, REQ-052. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-052")`, or `REQ-052` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth/test_roles.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-124 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
