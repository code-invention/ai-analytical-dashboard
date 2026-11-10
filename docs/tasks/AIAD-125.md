# AIAD-125: Add route role guards so Admin-only users get 403 on data APIs

**Story:** AIAD-65 · **Requirement IDs:** REQ-053 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Authorization. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-124
**Branch:** `feat/AIAD-125-route-role-guards` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
FastAPI dependencies `require_management` and `require_admin` protect every router; a registry test fails if a new data route has no guard.

## Context
- Files to change or add:
  - `backend/src/aiad/auth/guards.py`
  - `backend/tests/auth/test_guards.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-053`).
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
- [ ] Given an Admin without Management, when the Admin calls any dashboard, query, chat, upload or client route, then AIAD returns 403 (REQ-053).
- [ ] Given the route table, when the registry test runs, then every route except `/health` and `/api/auth/*` has a guard.
- [ ] Tests: Parametrised test over the FastAPI route table; names contain REQ-053. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-053")`, or `REQ-053` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth/test_guards.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-125 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
