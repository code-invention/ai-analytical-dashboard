---
key: AIAD-253
type: task
title: Add the MSAL login and callback routes for Entra ID
status: done
parent: AIAD-62
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1195
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/64
---
## Goal
`GET /api/auth/login` starts the Entra code flow with PKCE, state and nonce (MSAL for Python, confidential client); `GET /api/auth/callback` validates the ID token (issuer, audience, nonce, signature), discards all Entra tokens, creates the session through `app.login_create_session` and sets `__Host-aiad_session`.

Brief: [docs/tasks/AIAD-253.md](../../tasks/AIAD-253.md) · Requirements: REQ-050, REQ-068, REQ-052 · Sprint: 1 · Branch: `feat/AIAD-253-entra-login-callback-routes`

## Areas likely touched
- `backend/src/aiad/auth/oidc.py`, `auth/routes.py`, `backend/src/aiad/main.py`
- `backend/tests/auth/test_login.py`, `backend/pyproject.toml`, `backend/uv.lock`

## Acceptance checks
- Given a successful callback, when the response is inspected, then it sets only the session cookie (the login-flow cookie is cleared) and contains no access, refresh or ID token (REQ-068).
- Given `returnTo` values `//evil.example`, `/\evil.example`, `/%2F%2Fevil.example`, `%2F%5Cevil`, `javascript:alert(1)`, when the callback redirects, then the target is `/`; given `/dashboards/1?x=2`, then the target is that path.
- Given an ID token with a wrong signature, issuer, audience or nonce, when the callback runs, then it returns 400 and sets no session.
- Given a user without an AIAD group, when the callback runs, then it returns 403 and sets no session (REQ-052).

## Dependencies
- AIAD-122

## Log
- 2026-11-19 (tech-lead): split from AIAD-122 (PR #63). This item is the second PR; its branch is stacked on `feat/AIAD-122-entra-login-callback-session`.
- 2026-11-19: created; backlog -> in_progress
- 2026-11-19: in_progress -> in_review
- 2026-11-24 (orchestrator): in_review -> done
