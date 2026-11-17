# AIAD-116: Create app.tenant, tenant_group_map, user_account and web_session with RLS and seed the four tenants

**Story:** AIAD-63 · **Requirement IDs:** REQ-051, REQ-016, REQ-066, REQ-085 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Migration of tables with user personal data and the role map. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-115
**Branch:** `feat/AIAD-116-app-tenant-user-session-tables` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
The `app` schema holds the tenant registry (`code-invention`, `ew-tec`, `futurebrains` with status `onboarding`/`live`, and `eval` with `is_eval`), the group map, user accounts and hashed web sessions, each with `tenant_id NOT NULL`, ENABLE + FORCE RLS and policies.

## Context
- Files to change or add:
  - `backend/migrations/versions/0002_app_tenancy.py`
  - `backend/src/aiad/model/app.py` (SQLAlchemy models)
  - `backend/tests/db/test_app_tables.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-051`, `### REQ-016`, `### REQ-066`, `### REQ-085`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- `tenant_group_map.role` has a CHECK constraint `role IN ('management','admin')` (see the inactive-roles task).
- Session ID stored only as a hash.
- Only `aiad_owner` (CLI) writes `tenant_group_map`; `aiad_app` has SELECT only on it.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the migration, when it runs, then four tenants exist and EW-Tec and futurebrains have status `onboarding` (REQ-051, REQ-085).
- [ ] Given `aiad_app`, when it tries to INSERT into `tenant_group_map`, then Postgres rejects it.
- [ ] Given a pooled connection after a transaction with tenant settings ends (`current_setting('app.tenant_id', true)` gives `''`), when it queries a tenant table, then 0 rows return. Every tenant policy uses `NULLIF(current_setting('app.tenant_id', true), '')`, and every tenant table has `CHECK (tenant_id <> '')` (REQ-066; review of PR #45, AIAD-115; `docs/architecture.md` section 3.2).
- [ ] Tests: Integration tests; names contain REQ-051, REQ-066. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-051")`, or `REQ-051` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/db/test_app_tables.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-116 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
