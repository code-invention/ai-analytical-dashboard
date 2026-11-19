# AIAD-122: Implement Entra login and callback with PKCE, server session and a decoded returnTo check

**Story:** AIAD-62 · **Requirement IDs:** REQ-050, REQ-068, REQ-052 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Authentication. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-116, AIAD-101
**Branch:** `feat/AIAD-122-entra-login-callback-session` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

> Split on 2026-11-19 (Tech Lead): this task covers the session foundation. The MSAL login and callback routes moved to AIAD-253 (stacked PR).

## Goal
`GET /api/auth/login` starts the code flow with PKCE, state and nonce (MSAL for Python, confidential client); `GET /api/auth/callback` validates the ID token (issuer, audience, nonce, signature), discards all Entra tokens, creates `app.web_session` and sets `__Host-aiad_session` (httpOnly, Secure, SameSite=Lax, opaque ID, hash stored); unauthenticated API calls return 401.

## Context
- Files to change or add:
  - `backend/src/aiad/auth/routes.py`, `auth/oidc.py`, `auth/session.py`, `auth/return_to.py`
  - `backend/tests/auth/test_login.py`, `test_return_to.py`
- Interfaces to use or respect:
  - `/api/auth/login`, `/api/auth/callback` (docs/api/openapi.yaml, architecture §4.1)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-050`, `### REQ-068`, `### REQ-052`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Must merge before Gate 4: it removes the unauthenticated `GET /api/ping` from AIAD-113 (`ping.py`, `skeleton.ts` and the page check). The Gate 4 release pack lists it as a precondition (PR #40 review).
- No token reaches the browser (REQ-050, REQ-068).
- Remove the pre-auth `GET /api/ping` (AIAD-113) from `backend/src/aiad/main.py` if it exists, and point `frontend/e2e/skeleton.spec.ts` at `/health` (PR #6 review finding 3).
- Use a fake OIDC provider (local JWKS) in tests; no real Entra calls in CI.
- Review finding 2 (PR #5): `returnTo` is checked on the server after full URL-decoding (repeat decode until stable, max 3 rounds). Accept only a path that starts with exactly one `/`; reject `//`, `/\`, `\`, any scheme (`javascript:`, `http:`), any host, control characters, and percent-encoded forms such as `%2F%2F`, `%2F%5C`, `/%2F`, `%5C`; otherwise redirect to `/`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Logout, idle and absolute expiry, CSRF (next task).
- Group-to-role mapping (roles task).

## Done when
- [ ] Given a user without a session, when the user calls any `/api/*` path except `/api/auth/login` and `/api/auth/callback`, then AIAD returns 401 and the SPA redirects to login (REQ-050).
- [ ] Given the code after this PR, when the routes are listed, then no `/api/ping` route exists.
- [ ] Given `returnTo` values `//evil.example`, `/\evil.example`, `/%2F%2Fevil.example`, `%2F%5Cevil`, `javascript:alert(1)`, when `safe_return_to` checks them, then the result is `/`; given `/dashboards/1?x=2`, then the result is that path.
- [ ] Migration 0005 adds `app.session_lookup` and `app.login_create_session` (SECURITY DEFINER, fixed search_path, EXECUTE only for `aiad_app`); tenant RLS policies stay strict.
- [ ] Tests carry REQ IDs. Coverage >= 80% on changed lines. End-to-end check: `cd backend && uv run pytest -q tests/auth tests/db/test_session_functions.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-122 moved through `in_progress` -> `in_review` (with PR link) -> `done` with `node scripts/backlog.mjs`.
