---
key: AIAD-505
type: task
title: "HubSpot OAuth: provider entry, read scopes, sign-in texts and the lookup
  answer"
status: backlog
parent: AIAD-362
labels:
  - backend
  - frontend
  - risk:high
estimate: M
---
## Goal
An Admin connects HubSpot with "Connect with HubSpot". The sync of owners, companies and deals works with the OAuth access. The agent lookup answers "The source is not available." for an OAuth access. The values marked (C) for HubSpot are confirmed.

Brief: [docs/tasks/AIAD-505.md](../../tasks/AIAD-505.md) · Requirements: REQ-097, REQ-006, REQ-039, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-505-connect-with-hubspot` · Approx. lines: 250

## Areas likely touched
- `backend/src/aiad/sync/oauth_providers.py` (confirmed values), `backend/src/aiad/connectors/hubspot/connector.py`, `backend/src/aiad/agent/tools/live_lookup.py`, `backend/src/aiad/admin/access_messages.py`, `backend/tests/admin/`, `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`, `frontend/src/features/data-sources/connect-strings.ts` and tests.

## Acceptance checks
- Given the provider entry `hubspot`, then this task sets its flag `enabled` to true, and with the three settings the overview then has `oauthAvailable` true for it. Before this task it is false also with the settings (REQ-097).
- Given an environment with the HubSpot app settings, then step 1 for HubSpot offers "Connect with HubSpot" first and "Use an API key instead" (REQ-097).
- Given `start` for HubSpot, then the request asks for the four scopes of decision D6 only (REQ-097, REQ-006).
- Given an approved sign-in (fake HubSpot), then AIAD stores the tokens encrypted, the Admin returns to step 2, and the test names owners, companies and deals (REQ-097, REQ-068).
- Given a HubSpot source with an OAuth access, when the sync runs for longer than 30 minutes (moved clock), then it ends with success (REQ-097).
- Given a HubSpot source with an OAuth access, when the agent calls `live_lookup_hubspot`, then the answer is "The source is not available." and no request goes to HubSpot. With an API key access the lookup works as before (REQ-039).
- Given step 1 for HubSpot, then the help text names the HubSpot role with the label that the check with the registered app confirmed (REQ-097).
- Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR, a log or a screenshot (REQ-070).
- End-to-end check: `cd backend && uv run pytest -q tests/admin tests/agent/tools/test_live_lookup_moco_hubspot.py tests/connectors/hubspot && cd ../frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-492
- AIAD-493
- AIAD-468
- AIAD-494
- AIAD-504

## Log
- 2026-12-17 (main-session): created
