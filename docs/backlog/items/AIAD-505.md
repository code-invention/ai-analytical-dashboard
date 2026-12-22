---
key: AIAD-505
type: task
title: "HubSpot OAuth: provider entry, read scopes, sign-in texts and the lookup
  answer"
status: in_review
parent: AIAD-362
labels:
  - backend
  - frontend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/449
---
## Goal
An Admin connects HubSpot with "Connect with HubSpot". The sync of owners, companies and deals works with the OAuth access. The agent lookup answers "The source is not available." for an OAuth access. The values marked (C) for HubSpot are confirmed.

Brief: [docs/tasks/AIAD-505.md](../../tasks/AIAD-505.md) · Requirements: REQ-097, REQ-006, REQ-039, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-505-connect-with-hubspot` · Approx. lines: 250

## Areas likely touched
- `backend/src/aiad/sync/oauth_providers.py` (confirmed values), `backend/src/aiad/connectors/hubspot/connector.py`, `backend/src/aiad/agent/tools/live_lookup.py`, `backend/src/aiad/admin/access_messages.py`, `backend/tests/admin/`, `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`, `frontend/src/features/data-sources/connect-strings.ts` and tests.

## Acceptance checks
- Given the provider entry `hubspot` and a passed check with the registered app, then this task sets its flag `enabled` to true, and with the three settings the overview then has `oauthAvailable` true for it. Before the check passes it is false also with the settings (REQ-097).
- Given an environment with the HubSpot app settings, then step 1 for HubSpot offers "Connect with HubSpot" first and "Use an API key instead" (REQ-097).
- Given `start` for HubSpot, then the request asks for these four scopes only: `oauth`, `crm.objects.owners.read`, `crm.objects.companies.read` and `crm.objects.deals.read` (`oauth` and the three scopes of the sync, decision D6) (REQ-097, REQ-006).
- Given an approved sign-in (fake HubSpot), then AIAD stores the tokens encrypted, the Admin returns to step 2, and the test names owners, companies and deals (REQ-097, REQ-068).
- Given a HubSpot source with an OAuth access, when the sync runs for longer than 30 minutes (moved clock), then it ends with success (REQ-097).
- Given a HubSpot source with an OAuth access, when the agent calls `live_lookup_hubspot`, then the answer is "The source is not available." and no request goes to HubSpot. With an API key access the lookup works as before (REQ-039).
- Given step 1 for HubSpot, then the help text names the HubSpot role with the label that the check with the registered app confirmed (REQ-097).
- Given the check with the registered app, then the PR body says if HubSpot has a revoke call. With a revoke call, the provider table gets it, and the PR body says if the call accepts the refresh token and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for HubSpot (REQ-097, REQ-095).
- Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR, a log or a screenshot (REQ-070).
- End-to-end check: `cd backend && uv run pytest -q tests/admin tests/agent/tools/test_live_lookup_moco_hubspot.py tests/connectors/hubspot && cd ../frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-492
- AIAD-493
- AIAD-468
- AIAD-469
- AIAD-494
- AIAD-504

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): Review of PR 429 (findings 3 and 7): HubSpot documents DELETE /oauth/v1/refresh-tokens/{token}. Check it as the revoke call with the registered app (the token client sends it). The permission label "HubSpot Marketplace access" in REQ-097 is the expected label: confirm it with the registered app, and correct the requirement text if HubSpot shows another label.
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Backend part built in PR 433 against a fake HubSpot. The provider entry stays closed (enabled = False). Open: the checks with the registered app (AIAD-504) and the frontend part. A replacement tells the Admin where to remove the old connection, because HubSpot has no confirmed revoke call (ADR-009 item 10).
- 2026-12-17 (orchestrator): The frontend part is in the pull request of AIAD-508: tests for the HubSpot sign-in texts. The item stays in_review until the check with the registered HubSpot app (AIAD-504).
- 2026-12-22 (main-session): Tech Lead decision 2026-12-22: open the HubSpot sign-in like Asana, before the check with the registered app (ADR-009, note of 2026-12-22). PR switches enabled to True; the check on Dev follows when the settings are on Dev. If it fails, the flag goes back to False.
- 2026-12-22 (main-session): PR #449 (branch feat/AIAD-505-switch-on-hubspot-signin): switch-on only; Bot APPROVE on 1944e7d3. The item stays in_review after the merge: open are the Dev check with the registered app (the (C) values: PKCE, token rotation, revoke call, token host), the help text with the HubSpot role label, a sync longer than 30 minutes with OAuth, screenshots and axe checks.
