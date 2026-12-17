---
key: AIAD-491
type: task
title: "Shared OAuth module: provider table, token client and token storage by source"
status: done
parent: AIAD-362
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/431
---
## Goal
The OAuth token code has no Notion name in it. One provider table describes Notion, Asana, Jira and HubSpot. One token client talks to the token endpoint of each provider in its format. The refresh and the storage take the source as a parameter. Notion works as before.

Brief: [docs/tasks/AIAD-491.md](../../tasks/AIAD-491.md) · Requirements: REQ-097, REQ-099, REQ-096, REQ-066, REQ-070, REQ-077 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-491-shared-oauth-module` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/sync/oauth_providers.py` (new), `backend/src/aiad/sync/oauth_tokens.py`, `backend/src/aiad/sync/factories.py`, `backend/src/aiad/config.py`, `backend/migrations/versions/` (new), `deploy/compose.yaml`, `backend/tests/sync/`, `backend/tests/admin/test_notion_oauth.py` (unchanged expectations), `backend/tests/db/` (grant test).

## Acceptance checks
- Given the Notion tests of AIAD-384 (`backend/tests/admin/test_notion_oauth.py` and the refresh tests), when the suite runs, then they pass with no change in their expectations (REQ-096).
- Given a code exchange and a refresh for each provider against a fake token endpoint, then each request has the format of the provider table: where the client ID and secret go, and JSON or form encoding (REQ-097, REQ-099).
- Given a refresh response without a new refresh token, then the stored refresh token stays. Given a response with a new one, then AIAD stores it (REQ-097, REQ-099).
- Given `app.store_refreshed_token` with a source off the allow-list, then it raises SQLSTATE 22023. Given `asana`, `jira` or `hubspot` and the session of tenant A, then no row of tenant B changes (REQ-066).
- Given two parallel refreshes of one tenant and one source, then one call goes to the provider, and a refresh of another source of the same tenant does not wait for it (REQ-097).
- Given a token response with the identity of the approving user, then no stored value and no log line holds it (REQ-077, REQ-070).
- Given a provider whose three settings are not all set, then `oauth_configured` is false for that source only (REQ-097).
- Given a provider that is not enabled, when its three settings are set, then `oauth_configured` is false (REQ-097).
- Given the code of the OAuth module outside `oauth_providers.py`, then it has no provider name, no provider host and no provider-specific branch.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py tests/sync tests/db`

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): done -> in_review
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-491, 492, 493, 468 and 469 (one commit for each task, PR 431), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): in_review -> done
