---
key: AIAD-450
type: task
title: Add a fake IdP to the e2e stack and test the browser after a real login
  (no token in storage, responses or the URL)
status: backlog
parent: AIAD-80
labels:
  - qa
  - risk:low
estimate: M
---
## Goal
Requirement: REQ-068. Follow-up of AIAD-218 (`frontend/e2e/security.spec.ts`). That spec runs against a mocked API, because the e2e stack has no fake IdP. So no browser test shows what a real login leaves in the browser.
Add a fake OIDC provider (a container or a route) to the e2e stack and drive a real login in Playwright.
Brief: none yet; the Tech Lead plans the item.

Scope:
- A fake OIDC provider in the e2e stack (`deploy/compose.e2e.yaml`).
- The login flow in Playwright: login, callback, a page load, one write.
- The checks AIAD-218 could not do in the browser: the cookie attributes the real server sets, the real API responses, and the callback URL (the URL test left AIAD-218 and moves here).
- No access, refresh or ID token in storage, IndexedDB, caches, cookies, responses or the URL.

## Areas likely touched
- `deploy/compose.e2e.yaml`
- `frontend/e2e/`

## Acceptance checks
- Given a browser that logged in through the fake IdP, when storage, cookies, responses and the URL are inspected, then no token is found (REQ-068).
- Given the same login, when the cookies are read, then each cookie has the httpOnly, Secure and SameSite attributes the server sets.

## Dependencies
- AIAD-218

## Log
- 2026-12-09 (qa-engineer): created
