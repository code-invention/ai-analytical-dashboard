---
key: AIAD-122
type: task
title: Implement Entra login and callback with PKCE, server session and a
  decoded returnTo check
status: ready
parent: AIAD-62
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1190
---
## Goal
`GET /api/auth/login` starts the code flow with PKCE, state and nonce (MSAL for Python, confidential client); `GET /api/auth/callback` validates the ID token (issuer, audience, nonce, signature), discards all Entra tokens, creates `app.web_session` and sets `__Host-aiad_session` (httpOnly, Secure, SameSite=Lax, opaque ID, hash stored); unauthenticated API calls return 401.

Brief: [docs/tasks/AIAD-122.md](../../tasks/AIAD-122.md) · Requirements: REQ-050, REQ-068, REQ-052 · Sprint: 1 · Branch: `feat/AIAD-122-entra-login-callback-session`

## Areas likely touched
- `backend/src/aiad/auth/routes.py`, `auth/oidc.py`, `auth/session.py`, `auth/return_to.py`
- `backend/tests/auth/test_login.py`, `test_return_to.py`

## Acceptance checks
- Given a user without a session, when the user calls any `/api/*` path except `/api/auth/*`, then AIAD returns 401 and the SPA redirects to login (REQ-050).
- Given the code after this PR, when the routes are listed, then no `/api/ping` route exists.
- Given a successful callback, when the response is inspected, then it sets only the session cookie and contains no access, refresh or ID token (REQ-068).
- Given `returnTo` values `//evil.example`, `/\evil.example`, `/%2F%2Fevil.example`, `%2F%5Cevil`, `javascript:alert(1)`, when the callback redirects, then the target is `/`; given `/dashboards/1?x=2`, then the target is that path.

## Dependencies
- AIAD-116
- AIAD-101

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (orchestrator): Tech Lead decision 2026-11-17 (PR #47): look up the session by token hash before a tenant is set through a narrow SECURITY DEFINER function. It returns only the minimum columns, uses a fixed search_path, and grants EXECUTE only to the app role. Keep every tenant RLS policy strict; add no pre-login policy.
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
