---
key: AIAD-468
type: task
title: Refresh the OAuth access in the connection test, the dialog lists and the
  live lookup, for every provider
status: done
parent: AIAD-361
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/431
---
## Goal
An OAuth access also works in the API connection test, in the lists of the connect dialog and in the agent live lookup, for each provider. These callers get the token through the OAuth module, refresh it under the lock, and return `access_ended` when the refresh ends. Follow-up of AIAD-384 (PR 387, finding 12), widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 8).

Brief: [docs/tasks/AIAD-468.md](../../tasks/AIAD-468.md) · Requirements: REQ-096, REQ-097, REQ-099, REQ-070, REQ-090 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-468-oauth-refresh-all-callers` · Approx. lines: 380

## Areas likely touched
- `backend/src/aiad/sync/oauth_tokens.py`, `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/admin/access_messages.py`, `backend/src/aiad/agent/tools/live_lookup.py`, `backend/src/aiad/sync/factories.py` (agent path), `docs/api/openapi.yaml`, `backend/tests/admin/test_access_test.py`, `backend/tests/agent/tools/`.

## Acceptance checks
- Given a stored OAuth access that the provider refuses with a 401, when an Admin runs the connection test, then AIAD refreshes once, sends the call again once and the test passes, for each provider (REQ-096, REQ-097, REQ-099).
- Given a refresh that ends with `invalid_grant`, when an Admin runs the connection test, then it returns the failure class `access_ended` with the text of that source (REQ-090).
- Given a list in the connect dialog (TeamOS databases, Jira projects), when the stored access is refused with a 401 and can be refreshed, then the list loads after one refresh (REQ-096, REQ-097).
- Given a Management chat user whose live lookup gets a 401, when the stored access can be refreshed, then the lookup refreshes once under the lock and answers; when the refresh fails, then the lookup answers "not available" (REQ-096).
- Given a stored `expires_at` less than 5 minutes ahead, when one of these callers asks for the token, then AIAD refreshes first, and no token value is in a log, an audit row or a response (REQ-070).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_access_test.py tests/admin/test_teamos_databases.py tests/agent/tools/test_live_lookup.py`

## Dependencies
- AIAD-384
- AIAD-493

## Log
- 2026-12-09 (backend-engineer): created
- 2026-12-17 (main-session): Widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 8). New title, goal, checks, dependency AIAD-493 and a brief. The refresh before expires_at in the worker moved to AIAD-493.
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): done -> in_review
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-491, 492, 493, 468 and 469 (one commit for each task, PR 431), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): in_review -> done
