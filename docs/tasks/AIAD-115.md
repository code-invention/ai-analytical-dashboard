# AIAD-115: Set tenant, user and roles per transaction in the API and the worker

**Story:** AIAD-78 · **Requirement IDs:** REQ-066 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Core of tenant isolation for personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-114
**Branch:** `feat/AIAD-115-tenant-context-per-transaction` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
Every database transaction of the API (FastAPI dependency) and the worker (job wrapper) starts with `set_config('app.tenant_id'|'app.user_id'|'app.roles', :v, true)`; no code path opens a session without it.

## Context
- Files to change or add:
  - `backend/src/aiad/tenancy/context.py` (TenantContext dataclass, `tenant_session()` async context manager)
  - `backend/src/aiad/tenancy/deps.py` (FastAPI dependency)
  - `backend/src/aiad/tenancy/worker.py` (job wrapper: `app.roles = 'worker'`)
  - `backend/tests/tenancy/test_context.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Parameterised `set_config`, never string formatting.
- One engine per role (`aiad_app`, `aiad_worker`); pool size from `DATABASE_POOL_SIZE`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a transaction with settings that ends, when the same pooled connection runs a query without settings, then a RLS-protected table returns 0 rows (pool test, REQ-066).
- [ ] Given a request without a tenant context, when a repository opens a session, then it raises an error before any SQL runs.
- [ ] Tests: Integration tests with a temporary RLS table; names contain REQ-066. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-066")`, or `REQ-066` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/tenancy`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-115 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
