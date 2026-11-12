# AIAD-114: Create database roles, schemas and the set_config revoke with Alembic

**Story:** AIAD-78 · **Requirement IDs:** REQ-066, REQ-067, REQ-016 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Database migration that sets the access model for personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-104
**Branch:** `feat/AIAD-114-db-roles-schemas` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
Alembic runs as `aiad_owner` and creates schemas `raw`, `core`, `curated`, `app`, `agent`, the roles `aiad_app`, `aiad_worker`, `aiad_ai`, `aiad_curated_owner` with the grants of architecture §3.3, and revokes EXECUTE on `pg_catalog.set_config(text,text,boolean)` from PUBLIC (grant to `aiad_app`, `aiad_worker`, `aiad_owner` only).

## Context
- Files to change or add:
  - `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/versions/0001_roles_schemas.py`
  - `deploy/db-init/01-roles.sh` (creates login roles from `AIAD_*_DB_PASSWORD` at first start)
  - `backend/tests/db/test_roles.py`
  - `backend/tests/db/test_migration_heads.py` (one Alembic head; PR #6 review finding 5)
- Interfaces to use or respect:
  - Role and privilege table: architecture §3.3.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-066`, `### REQ-067`, `### REQ-016`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- No application role is superuser or has BYPASSRLS; only `aiad_owner` has BYPASSRLS.
- Migrations are expand-and-contract (architecture §11).
- Default privileges so new tables in `curated` are SELECT-only for `aiad_ai`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The backend runtime image contains `alembic.ini` and `migrations/`, and `docker compose --env-file deploy/.env.example -f deploy/compose.yaml run --rm migrate` reaches the database (PR #17 review).
- [ ] Given `aiad_ai`, when it calls `set_config('app.tenant_id', 'x', true)`, then Postgres returns "permission denied" (REQ-066, REQ-067).
- [ ] Given the roles, when a test lists `pg_roles`, then only `aiad_owner` has `rolbypassrls`.
- [ ] Given the revisions in `backend/migrations/versions/`, when the backend tests run in CI, then a test fails if `alembic heads` shows more than one head.
- [ ] Tests: pytest integration tests against Postgres 16 + pgvector; names contain REQ-066, REQ-067. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-066")`, or `REQ-066` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/db/test_roles.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-114 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
