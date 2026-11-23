---
key: AIAD-122
type: task
title: Implement Entra login and callback with PKCE, server session and a
  decoded returnTo check
status: done
parent: AIAD-62
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1190
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/63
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
- Given `returnTo` values `//evil.example`, `/\evil.example`, `/%2F%2Fevil.example`, `%2F%5Cevil`, `javascript:alert(1)`, when `safe_return_to` checks them, then the result is `/`; given `/dashboards/1?x=2`, then the result is that path.
- Moved to AIAD-253: the callback sets only the session cookie with no token (REQ-068), and the callback redirect uses the checked `returnTo`.

## Dependencies
- AIAD-116
- AIAD-101

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (orchestrator): Tech Lead decision 2026-11-17 (PR #47): look up the session by token hash before a tenant is set through a narrow SECURITY DEFINER function. It returns only the minimum columns, uses a fixed search_path, and grants EXECUTE only to the app role. Keep every tenant RLS policy strict; add no pre-login policy.
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-19: ready -> in_progress
- 2026-11-19 (tech-lead): split decision. AIAD-122 (PR A) keeps return_to, migration 0005, the session module with the 401 middleware, the config settings and the /api/ping removal. New item AIAD-253 (PR B) holds the MSAL login and callback routes; it depends on AIAD-122 and its branch is stacked on this one.
- 2026-11-19 (tech-lead): accepted the second SECURITY DEFINER function app.login_create_session, with the minimal group-to-role mapping; the full mapping stays in AIAD-124.
- 2026-11-19 (tech-lead): accepted as a temporary rule that a user in several tenants gets the alphabetically first tenant until the tenant switch (AIAD-124).
- 2026-11-19 (tech-lead): accepted the signed, 10-minute __Host-aiad_login cookie for the PKCE verifier.
- 2026-11-19 (tech-lead): accepted that only /api/auth/login and /api/auth/callback are public (ADR-004 wins over the brief's "/api/auth/*").
- 2026-11-19: in_progress -> in_review
- 2026-11-23 (orchestrator): in_review -> done
