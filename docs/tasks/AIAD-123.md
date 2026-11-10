# AIAD-123: Add logout, session idle and absolute expiry, and CSRF double-submit with Origin check

**Story:** AIAD-80 · **Requirement IDs:** REQ-050, REQ-068 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Authentication and session security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-122
**Branch:** `feat/AIAD-123-logout-expiry-csrf` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
`POST /api/auth/logout` deletes the server session; sessions expire after 60 minutes idle and 8 hours absolute (`SESSION_IDLE_MINUTES`, `SESSION_ABSOLUTE_HOURS`); `GET /api/auth/csrf` issues a token signed with `SESSION_SECRET`; every state-changing request needs a matching `X-CSRF-Token` header and an allowed `Origin`.

## Context
- Files to change or add:
  - `backend/src/aiad/auth/csrf.py`, `auth/session.py`, `auth/routes.py`
  - `backend/tests/auth/test_session.py`, `test_csrf.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-050`, `### REQ-068`).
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
- [ ] Given a signed-in user, when the user signs out, then the session row is gone and the old cookie gets 401 (REQ-050).
- [ ] Given a POST, PUT or DELETE without a valid CSRF token or with a foreign Origin, when it reaches the API, then AIAD returns 403 (REQ-068).
- [ ] Given 61 idle minutes or 8 hours since login, when the next request arrives, then AIAD returns 401.
- [ ] Tests: Integration tests with a frozen clock; a parametrised test over every registered state-changing route, so new routes are covered automatically; names contain REQ-068. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-050")`, or `REQ-050` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth/test_session.py tests/auth/test_csrf.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-123 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
