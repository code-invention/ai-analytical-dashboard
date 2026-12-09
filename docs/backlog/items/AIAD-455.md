---
key: AIAD-455
type: task
title: Disable the OpenAPI schema route outside Dev
status: backlog
parent: AIAD-80
labels:
  - backend
  - risk:medium
estimate: S
---
## Goal
`GET /openapi.json` needs no session, because `openapi_url` is not disabled (`backend/src/aiad/main.py`, line 80: only `docs_url` and `redoc_url` are `None`). nginx does not proxy it, so only the Compose network reaches it. The security review pack (AIAD-218, section 5) lists the route. Set `openapi_url=None` when `AIAD_ENV` is not `dev`, and update the review pack.

The route-table tests read `app.openapi()` directly (for example `backend/tests/auth/test_csrf.py`, line 40). That method works without the route; check that no other test or tool fetches `/openapi.json` in Staging or Production.

Source: PR #352 review (AIAD-218), finding 6 (requirement gap, OQ-38), and the follow-up note on AIAD-218. Requirements: REQ-068, REQ-064 · Not planned in a sprint (no brief; the Tech Lead plans it). Risk: risk:medium (the app setting per environment; no auth or data change).

## Areas likely touched
- `backend/src/aiad/main.py`
- `backend/tests/` (a test per environment)
- `docs/security/review-pack.md` (section 5)

## Acceptance checks
- Given `AIAD_ENV=staging` or `production`, when a client calls `GET /openapi.json`, then the API answers 404 (REQ-068, REQ-064).
- Given `AIAD_ENV=dev`, then `GET /openapi.json` still returns the schema.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #352 review (finding 6)
