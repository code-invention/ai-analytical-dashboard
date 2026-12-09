---
key: AIAD-218
type: task
title: Add browser token and CSRF E2E tests and prepare the endpoint security
  review pack
status: done
parent: AIAD-80
labels:
  - qa
  - risk:medium
  - sprint-3
estimate: M
rank: 3280
---
## Goal
Playwright checks that after login no access or refresh token is in cookies (except the httpOnly session), storage or responses; a test calls every state-changing route without CSRF and expects 403; `docs/security/review-pack.md` lists TLS, headers, open ports, routes without auth, SSH set-up and the OWASP Top 10 results for IT Operations (OQ-38).

Brief: [docs/tasks/AIAD-218.md](../../tasks/AIAD-218.md) · Requirements: REQ-068, REQ-064, REQ-050, REQ-070 · Sprint: 3 · Branch: `test/AIAD-218-security-checks-review-pack`

## Areas likely touched
- `frontend/e2e/security.spec.ts`
- `backend/tests/security/test_csrf_all_routes.py`
- `docs/security/review-pack.md`

## Acceptance checks
- Given a login through the fake OIDC provider of the backend tests, when the responses and cookies are inspected, then no token is found (REQ-068). Pass: `backend/tests/security/test_no_token_in_responses.py`.
- Given a logged-in browser, when storage is inspected, then no token is found (REQ-068). Pass on a mocked API: `frontend/e2e/security.spec.ts`. Open for a real login through a fake IdP in the e2e stack: AIAD-450.
- Given the pack, when IT Operations reviews it, then each OWASP item has evidence or a finding.

## Dependencies
- AIAD-123
- AIAD-113

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (qa-engineer): ready -> in_progress
- 2026-12-09 (qa-engineer): in_progress -> in_review (PR #352 https://github.com/code-invention/ai-analytical-dashboard/pull/352)
- 2026-12-09: Known limit: the e2e stack has no fake IdP (the backend tests have one), so the browser spec (frontend/e2e/security.spec.ts) runs against a mocked API. It checks SPA storage, IndexedDB, caches and document.cookie only. Real cookie attributes and responses are covered by backend/tests/security/test_no_token_in_responses.py, test_login.py and test_csrf.py.
- 2026-12-09: Follow-up idea: GET /openapi.json needs no session and openapi_url is not disabled; nginx does not proxy it, so only the Compose network reaches it. A follow-up may disable openapi_url outside Dev. Listed in the review pack section 5.
- 2026-12-09 (qa-engineer): Review round 2: the browser spec runs against a mocked API because the repo has no fake IdP. A follow-up item is needed for a fake IdP in the e2e stack, so REQ-068 can be checked on real cookies and real API responses.
- 2026-12-09 (qa-engineer): Review round 3: option (a) done (backend test with the fake OIDC provider, no token in any response or Set-Cookie). The follow-up for a fake IdP in the e2e stack is filed as AIAD-450; the URL test moved there. Decided by the Orchestrator under the Tech Lead's standing instruction of 2026-12-09.
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): The no-token check of REQ-068 runs in a backend test with the fake OIDC provider; the browser half moved to AIAD-450 (no sprint label, the Tech Lead plans it), so item 1 of the brief's Done when is met only in part. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #352); the follow-up AIAD-455 disables /openapi.json outside Dev.
