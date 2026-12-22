---
key: AIAD-469
type: task
title: Revoke the OAuth access at the provider on remove and replace, for every
  provider
status: done
parent: AIAD-361
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/431
---
## Goal
"Remove access" and a replacement end the old OAuth access at the provider, for each provider that has a revoke call. For a provider without one, the warning tells the Admin where to remove the AIAD connection. Follow-up of AIAD-384 (PR 387, finding 12), widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 10, and item 8 of the Amendment 2026-12-07).

Brief: [docs/tasks/AIAD-469.md](../../tasks/AIAD-469.md) · Requirements: REQ-096, REQ-097, REQ-099, REQ-002, REQ-070, REQ-095 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-469-oauth-revoke-per-provider` · Approx. lines: 350

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/admin/oauth.py`, `backend/src/aiad/sync/oauth_tokens.py`, `backend/src/aiad/sync/oauth_providers.py`, `docs/api/openapi.yaml`, `docs/architecture.md`, `backend/tests/admin/test_connector_manage.py`.

## Acceptance checks
- Given a stored OAuth access of a provider with a revoke call, when an Admin removes the access, then AIAD calls the revoke endpoint, deletes the row and pauses the source (REQ-096, REQ-097, REQ-099, REQ-002).
- Given a revoke that fails (network error or 5xx), when an Admin removes the access, then the row is still deleted, the log holds the failure class only, and the Admin sees the warning to remove the AIAD connection in the settings of the provider (REQ-095).
- Given a revoke that returns 401, when the refresh works, then AIAD refreshes once under the lock and revokes again with the new token; given a refresh that returns `invalid_grant`, then AIAD does not revoke again and deletes the row (REQ-096).
- Given an Admin who replaces an OAuth access of Asana, Jira or HubSpot with a new sign-in, when the new refresh token differs from the old one, then AIAD saves the new access and then revokes the old grant with the old refresh token; when the two values are equal, then AIAD does not revoke (REQ-095, REQ-097, REQ-099).
- Given an Admin who replaces an OAuth access with an API key, then AIAD ends the old OAuth access at the provider. Given a revoke that fails in a replacement, then the replacement still works and the log holds the failure class only (REQ-095).
- Given a replacement of a Notion access, then the `bot_id` rule holds, and its tests of AIAD-384 pass with no change in their expectations (REQ-096).
- Given a provider whose table entry says that AIAD does not revoke on a replacement, when an Admin replaces the access with a new sign-in, then AIAD saves the new access and sends no revoke call (REQ-097, REQ-099).
- Given a provider without a revoke call, when an Admin removes the access, then AIAD deletes the row, and the warning names the place in the provider settings where the Admin removes the connection (REQ-097).
- Given the build-time check of item 8 for Notion, then the PR body has the result, or says that the check is open because Dev has no Notion sign-in settings (a Tech Lead merge path holds the table: the Tech Lead adds the result to ADR-009). The provider tasks record the result for Asana, HubSpot and Jira.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_manage.py tests/admin/test_notion_oauth.py`

## Dependencies
- AIAD-384
- AIAD-468
- AIAD-491
- AIAD-492

## Log
- 2026-12-09 (backend-engineer): created
- 2026-12-17 (main-session): Widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 10). New title, goal, checks, dependency AIAD-491 and a brief.
- 2026-12-17 (main-session): Review of PR 429 (finding 8): this item depends on AIAD-384, AIAD-468, AIAD-491 and AIAD-492. The log line of 2026-12-17 names AIAD-491 only.
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): done -> in_review
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-491, 492, 493, 468 and 469 (one commit for each task, PR 431), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): Review of PR 431 (finding 1): the page does not show the warning yet. AIAD-513 builds it in the frontend pull request. AIAD-469 moves to done with AIAD-513, not before. Open for the Tech Lead: the build-time check for Notion (does the revoke call accept a refresh token) is not done; until then a Notion replacement can end with the warning.
- 2026-12-17 (main-session): Review of PR 431 (third review, finding 1): after a replacement, revoke_after_replace returns no result for a provider without a revoke call (Jira, HubSpot) and for an entry with revoke_on_replace = False, so no warning shows. ADR-009 asks for the warning in both cases. It cannot occur while only Notion is enabled. The provider pull request (AIAD-507, 505, 503) builds it before a provider is enabled.
- 2026-12-17 (orchestrator): in_review -> done
- 2026-12-17 (orchestrator): Done with AIAD-513 (PR 434): the page shows the three warnings. The warning for a provider without a revoke call is in PR 433 (not_revoked, flag revoke=none).
