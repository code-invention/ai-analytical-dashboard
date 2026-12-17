---
key: AIAD-503
type: task
title: "Asana OAuth: provider entry, read scopes and sign-in texts"
status: in_review
parent: AIAD-489
labels:
  - backend
  - frontend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/441
---
## Goal
An Admin connects Asana with "Connect with Asana": sign in, approve, done. The Admin types no token, and AIAD finds the workspace. The values marked (C) for Asana are confirmed with the registered app.

Brief: [docs/tasks/AIAD-503.md](../../tasks/AIAD-503.md) · Requirements: REQ-099, REQ-068, REQ-070, REQ-076 · Risk: risk:high · Estimate: S · Branch: `feat/AIAD-503-connect-with-asana` · Approx. lines: 150

## Areas likely touched
- `backend/src/aiad/sync/oauth_providers.py` (confirmed values), `backend/src/aiad/admin/access_messages.py`, `backend/tests/admin/` (Asana sign-in path), `frontend/src/features/data-sources/connect-strings.ts`, `frontend/src/features/data-sources/` tests, `frontend/e2e/`.

## Acceptance checks
- Given the provider entry `asana`, then this task sets its flag `enabled` to true, and with the three settings the overview has `oauthAvailable` true for it. Without the settings it is false. The check with the registered app follows on Dev at once; if it fails, the flag goes back to false (ADR-009, note of 2026-12-17; REQ-099).
- Given an environment with the Asana app settings, then step 1 for Asana offers "Connect with Asana" first and "Use an API key instead" (REQ-099).
- Given `start` for Asana, then the request asks for `workspaces:read`, `projects:read` and `tasks:read` only and uses PKCE with S256 (REQ-099).
- Given an approved sign-in (fake Asana), then AIAD stores the tokens encrypted, the Admin returns to step 2, the test passes, and step 3 shows the workspace without a typed value (REQ-099, REQ-068).
- Given an error return from Asana, then AIAD saves nothing, step 1 says so, and "Use an API key instead" stays available (REQ-099).
- Given an Asana access token that is older than one hour (moved clock), then a connection test and a first import work without an action of the Admin (REQ-099).
- Given the workspace list and the project list of step 3, when the stored Asana access is older than one hour or Asana answers 401, then AIAD refreshes once under the lock, the list loads, and no token value is in the response (REQ-099, REQ-070).
- Given a refresh that Asana refuses, then the card says "The Asana access ended. Connect Asana again." (REQ-099).
- Given the check with the registered app, then the PR body says if the revoke call accepts the refresh token, and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for Asana (REQ-099, REQ-095).
- Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR, a log or a screenshot (REQ-070).
- End-to-end check: `cd backend && uv run pytest -q tests/admin && cd ../frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-492
- AIAD-493
- AIAD-468
- AIAD-469
- AIAD-494
- AIAD-500
- AIAD-502

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Backend part built in PR 433 against a fake Asana. The provider entry stays closed (enabled = False). Open: the checks with the registered app (AIAD-502), the test workspace (AIAD-501) and the frontend part.
- 2026-12-17 (orchestrator): The frontend part is in the pull request of AIAD-508: Asana shows the button "Connect with Asana" and the sign-in texts. The item stays in_review until the check with the registered Asana app (AIAD-502).
- 2026-12-17 (orchestrator): From the review of PR 440, for the switch-on PR: (1) docs/user-guide.md section 8.2: for TeamOS the button is always visible and is disabled with a note when the sign-in is not set up; update also the dated sentence on 2026-12-17. (2) docs/architecture.md 5.4: AIAD-503, 505 and 507 are in the 'Built' list, but their check with the registered app is open. (3) docs/technical/connectors.md line 24 and docs/architecture.md line 194 say that no webhook route exists; it is built and off by default (WEBHOOKS_ENABLED).
- 2026-12-17 (orchestrator): 2026-12-17: the Tech Lead accepted that the flag goes on before the check with the registered app, because the check needs an open sign-in on Dev. PR 441 sets the flag; PR 433 has the build. Merge only after the Tech Lead says that the Asana settings are on Dev. The check follows at once; if it fails, the flag goes back to False.
- 2026-12-17 (orchestrator): Check on Dev by the Tech Lead: the sign-in with the registered app works. At a second sign-in, Asana skips its approval page. Found: Remove access sends the access token, which the Asana revoke call rejects; AIAD-520 fixes it. Open: first import with the three scopes, refresh after one hour, revoke of a first grant leaves a second sign-in in use.
- 2026-12-17 (orchestrator): The Asana account lists AIAD under Settings, Integrations, Authorized integrations, with the button Deauthorize (Tech Lead, Dev check). AIAD-520 corrects the text in AIAD.
