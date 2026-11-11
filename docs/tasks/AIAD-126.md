# AIAD-126: Add login redirect, no-access page, tenant switch and sign-out to the frontend

**Story:** AIAD-62 · **Requirement IDs:** REQ-050, REQ-051, REQ-052, REQ-054 · **Labels:** frontend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Authentication flow in the browser. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-124, AIAD-105
**Branch:** `feat/AIAD-126-frontend-login-tenant-switch` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
The SPA redirects to `/api/auth/login?returnTo=<path>` on 401, shows a "no access" page for users without a role, shows the active tenant in the header with a switch for multi-tenant users, sends the CSRF header on every state-changing call, and offers sign-out.

## Context
- Files to change or add:
  - `frontend/src/api/client.ts` (fetch wrapper: 401 handling, CSRF header)
  - `frontend/src/routes/no-access.tsx`, `frontend/src/components/TenantSwitch.tsx`
  - `frontend/e2e/auth.spec.ts` (mocked API)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-050`, `### REQ-051`, `### REQ-052`, `### REQ-054`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No token or user secret in localStorage or sessionStorage (REQ-068).
- No route or page for the employee, team lead or client roles (REQ-054).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a 401 from the API, when any page loads, then the browser goes to the login URL with the current path as `returnTo`.
- [ ] Given a user in two tenants, when the user picks the other tenant, then the header shows it and data reloads.
- [ ] Tests: Vitest for the client wrapper; Playwright with route mocks; names contain REQ-050, REQ-051. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-050")`, or `REQ-050` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/api && npx playwright test e2e/auth.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-126 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
