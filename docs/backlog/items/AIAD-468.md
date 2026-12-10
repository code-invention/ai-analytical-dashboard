---
key: AIAD-468
type: task
title: Refresh the Notion OAuth access in the connection test and the live lookup
status: backlog
parent: AIAD-361
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
The Notion OAuth access also works in the API connection test and in the live lookup, as ADR-009 items 4 and 5 say. They refresh on a 401 under the lock, the connection test returns `access_ended` when the refresh ends, and the access is refreshed 5 minutes before `expires_at` when Notion sends `expires_in`. Follow-up of AIAD-384 (PR 387, finding 12). Requirements: REQ-096, REQ-070.

## Areas likely touched
- `backend/src/aiad/sync/oauth_tokens.py`, `backend/src/aiad/admin/connectors.py` (connection test, database list), `backend/src/aiad/agent/tools/live_lookup.py`, `backend/src/aiad/sync/factories.py` (agent path reads through `app.agent_source_credential('notion')`), `docs/api/openapi.yaml`.

## Acceptance checks
- Given a stored OAuth access that Notion refuses with a 401, when an Admin runs the connection test, then AIAD refreshes once, sends the call again once and the test passes (REQ-096).
- Given a refresh that ends with `invalid_grant`, when an Admin runs the connection test, then it returns the failure class `access_ended` with the text "The Notion access ended. Connect TeamOS again." (REQ-096).
- Given a Management chat user whose live lookup gets a 401, when the stored access can be refreshed, then the lookup refreshes once under the lock and answers; when the refresh fails, then the lookup answers "not available" (REQ-096).
- Given a stored `expires_at` less than 5 minutes ahead, when any Notion caller asks for the token, then AIAD refreshes first, and no token value is in a log, an audit row or a response (REQ-070).

## Dependencies
- AIAD-384

## Log
- 2026-12-09 (backend-engineer): created
