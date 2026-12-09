---
key: AIAD-412
type: task
title: "Close the test and contract gaps of the connect API: 501 and 503 paths,
  both 422 shapes and the audit action of two first connects"
status: backlog
parent: AIAD-366
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2910
---
## Goal
The connect API has a test for each reachable branch and failure path. Its OpenAPI 422 describes every body that it returns. Two first connects at the same time write one `connector.access_saved` and one `connector.access_replaced` row.

Brief: [docs/tasks/AIAD-412.md](../../tasks/AIAD-412.md) · Requirements: REQ-089, REQ-090, REQ-070, REQ-002 · Risk: risk:high (credential write path, ADR-009) · Estimate: M · Sprint: not planned (rank 2910) · Branch: `fix/AIAD-412-connect-api-gaps` · Approx. lines: 220 · Tokens: ≈1.3M

Source: PR #286 reviews (heads b64dfc0, 8186e38 and ca37b6b).

## Areas likely touched
- `backend/src/aiad/admin/connectors.py` (`connect_connector`, about lines 316-372)
- `backend/src/aiad/sync/credentials.py` (`save_credentials`)
- `backend/tests/admin/test_connector_connect.py`
- `docs/api/openapi.yaml` (connect request schema and 422, about lines 925-950)

## Acceptance checks
- Given no connector factory (501) or no encryption key (503), when an Admin connects, then the answer is the problem response and no credential, connector or audit row is written (REQ-089).
- Given a failed connect with a different `baseUrl` on a row with `paused: true`, then the stored config is unchanged and `POST /{source}/test` still passes with the old secret (REQ-089).
- Given a factory that raises an error whose message holds the secret, then the secret is in neither the 200 `{ok:false}` response, the logs nor the audit rows (REQ-070).
- Given two first connects of TeamOS at the same time, then the audit has one `connector.access_saved` and one `connector.access_replaced` row (REQ-089).
- The connect 422 in `docs/api/openapi.yaml` documents the form error and the problem+json body; the request schema has `additionalProperties: false` and the `maxLength` limits.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_connect.py tests/auth/test_csrf.py`

## Dependencies
- AIAD-411

## Log
- 2026-12-08 (planner): created
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning (docs/plan.md counted it in sprint 3); the Tech Lead decides
