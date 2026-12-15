---
key: AIAD-469
type: task
title: Revoke the Notion OAuth access at Notion on remove and replace
status: backlog
parent: AIAD-361
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
"Remove access" and "replace access" revoke the OAuth access at Notion (`POST /v1/oauth/revoke`, timeout 10 s) as ADR-009 item 8 says, and the build-time check of that item runs. Follow-up of AIAD-384 (PR 387, finding 12). Requirements: REQ-096, REQ-002, REQ-070.

## Areas likely touched
- `backend/src/aiad/admin/connectors.py` (remove and replace paths), `backend/src/aiad/sync/oauth_tokens.py` (revoke call, refresh once on 401), `docs/api/openapi.yaml`, `docs/architecture.md`.

## Acceptance checks
- Given a stored OAuth access, when an Admin removes the access, then AIAD calls the revoke endpoint with the access token, deletes the row and pauses the source (REQ-096, REQ-002).
- Given a revoke that fails (network error or 5xx), when an Admin removes the access, then the row is still deleted, the log holds the failure class only, and the Admin sees the warning to remove the AIAD connection in the Notion settings (REQ-096).
- Given a revoke that returns 401, when the refresh works, then AIAD refreshes once under the lock and revokes again with the new token; given a refresh that returns `invalid_grant`, then AIAD does not revoke again and deletes the row (REQ-096).
- Given an Admin who replaces an OAuth access with a new one or with an API key, then the old OAuth access is revoked first and a revoke failure does not stop the replacement (REQ-096).
- Given the build-time check of ADR-009 item 8 (does `oauth/revoke` accept a refresh token), when the check ran against a test integration, then its result is written into the ADR amendment note or an open question (a Tech Lead merge path: the Orchestrator reports it to the Tech Lead) (REQ-096).

## Dependencies
- AIAD-384
- AIAD-468

## Log
- 2026-12-09 (backend-engineer): created
