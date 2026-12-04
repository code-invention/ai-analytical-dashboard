---
key: AIAD-308
type: task
title: Document the error responses of the approvals endpoints in openapi.yaml
status: backlog
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
`docs/api/openapi.yaml` documents only 200/409 for `POST /api/approvals/{proposalId}/approve` and 204 for `POST /api/approvals/{proposalId}/reject`. The AIAD-176 implementation (PR #203) also returns Problem responses: approve 403, 404, 409 (state, hash or dashboard mismatch), 422; reject 403, 404, 409, 422 (PR #203 at 923e25e). The cut-down PR #203 (decision only, no graph resume; the resume moves to AIAD-309) returns no 502 and no 503. Document the 422 causes: approve returns 422 for a body that fails `ApproveBody` validation (`extra="forbid"`) and for a stored spec that no longer passes `WidgetSpec` validation; reject (and approve) return 422 for a malformed `proposalId` (a typed UUID path parameter; `RequestValidationError` is mapped to Problem in `main.py`). Document them as `application/problem+json` so the contract matches the code. Origin: PR #203 review finding (AIAD-176), deferred because PR #204 owned openapi.yaml in that batch.

## Areas likely touched
- `docs/api/openapi.yaml` (paths `/api/approvals/{proposalId}/approve` and `/reject`)

## Acceptance checks
- Every status code that `backend/src/aiad/api/approvals.py` returns is listed for its path, with the Problem schema.
- The OpenAPI lint in CI stays green.

## Dependencies
- AIAD-176

## Log
- 2026-12-04 (orchestrator): created
