# AIAD-253: Add the MSAL login and callback routes for Entra ID

**Story:** AIAD-62 · **Requirement IDs:** REQ-050, REQ-068, REQ-052 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Authentication. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-122 (PR #63). This PR is stacked on that branch and has base `development`.
**Branch:** `feat/AIAD-253-entra-login-callback-routes`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
Add the two public auth routes on top of the session foundation of AIAD-122: `GET /api/auth/login` (MSAL code flow, PKCE, state, nonce) and `GET /api/auth/callback` (ID token check, session creation, cookie, redirect to the checked `returnTo`).

## Context
- Split from AIAD-122 by the Tech Lead on 2026-11-19. AIAD-122 holds `return_to.py`, migration 0005, `session.py` and the 401 middleware.
- Files: `backend/src/aiad/auth/oidc.py`, `auth/routes.py`, `main.py`, `backend/tests/auth/test_login.py`, `pyproject.toml`, `uv.lock`, `deploy/.env.example`.
- The PKCE flow state lives in a signed, 10-minute `__Host-aiad_login` cookie (Tech Lead decision, 2026-11-19); the callback clears it.
- Settings come from the environment: `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REDIRECT_URI`, `ENTRA_CLIENT_SECRET`, `SESSION_SECRET`, `SESSION_ABSOLUTE_HOURS`. Without them login returns 503.

## Constraints
- No token reaches the browser or the logs. Tests use a fake IdP (local RSA key) and a fake MSAL app; no real Entra call. Synthetic data only.
- New runtime dependencies: `msal` and `pyjwt[crypto]` (MIT; both named by ADR-004).

## Out of scope
- Logout, idle expiry, CSRF; full group-to-role mapping, tenant switch (AIAD-124).

## Done when
- [ ] Given a successful callback, when the response is inspected, then it sets only the session cookie and contains no access, refresh or ID token (REQ-068).
- [ ] Given `returnTo` values `//evil.example`, `/\evil.example`, `/%2F%2Fevil.example`, `%2F%5Cevil`, `javascript:alert(1)`, when the callback redirects, then the target is `/`; given `/dashboards/1?x=2`, then the target is that path.
- [ ] Bad signature, issuer, audience or nonce gives 400 and no session; a user without an AIAD group gets 403 (REQ-052).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth/test_login.py`
- [ ] Lint, type check and tests green; coverage >= 80% on changed lines; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-253 moved to `in_review` with the PR link, then `done`.
