---
key: AIAD-507
type: task
title: "Jira OAuth: site discovery, cloud ID and API calls through api.atlassian.com"
status: in_review
parent: AIAD-362
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/433
---
## Goal
With a Jira OAuth access, AIAD finds the Jira site of the access, stores its ID and address, and the Jira connector reads the same data through `api.atlassian.com`. The API token path does not change.

Brief: [docs/tasks/AIAD-507.md](../../tasks/AIAD-507.md) · Requirements: REQ-097, REQ-004, REQ-010, REQ-039, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-507-jira-oauth-site-and-gateway` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/admin/oauth.py`, `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/connectors/jira/connector.py`, `backend/src/aiad/sync/http.py`, `backend/src/aiad/sync/factories.py`, `backend/src/aiad/sync/connector_config.py`, `backend/src/aiad/sync/oauth_providers.py` (confirmed values), `docs/api/openapi.yaml`, `backend/tests/connectors/jira/`, `backend/tests/admin/`.

## Acceptance checks
- Given the provider entry `jira` and a passed check with the registered app, then this task sets its flag `enabled` to true, and with the three settings the overview then has `oauthAvailable` true for it. Before the check passes it is false also with the settings (REQ-097).
- Given the Jira tests of the API token path (`backend/tests/connectors/jira/`), when the suite runs, then they pass with no change in their expectations (REQ-004).
- Given an approved sign-in that covers one site (fake Atlassian), then the config holds the `cloudId` and the address of that site, and no site name (REQ-097).
- Given an approved sign-in that covers two sites, then `sites` returns both, and `PUT` with the `cloudId` of one of them stores it with the address from the list (REQ-097).
- Given a `cloudId` that is not in the list or that has the wrong form, then the answer is 422 and nothing is stored (REQ-068).
- Given a Jira source with an OAuth access, when the sync runs, then each request goes to `api.atlassian.com` under `/ex/jira/<cloudId>/`, and the stored issues, status changes, sprints and projects are equal to those of the API token path for the same fake data (REQ-004, REQ-010).
- Given `GET /api/admin/connectors/jira/sites` or the Jira project list of the dialog, when the stored access is expired or Atlassian answers 401, then AIAD refreshes once under the lock, the list loads, and no token value is in the response (REQ-097, REQ-070).
- Given a refresh that Atlassian refuses, then the card says "The Jira access ended. Connect Jira again." (REQ-097).
- Given a Jira source with an OAuth access, when the agent calls `live_lookup_jira`, then the request goes to `api.atlassian.com` under `/ex/jira/<cloudId>/`, and the lookup answers as with an API token (REQ-039).
- Given the check with the registered app, then the PR body says if Atlassian has a revoke call. With a revoke call, the provider table gets it, and the PR body says if the call accepts the refresh token and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for Jira (REQ-097, REQ-095).
- Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR or a log (REQ-070).
- `docs/api/openapi.yaml` has the `sites` route and the `cloudId` key.
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/jira tests/admin tests/sync/test_http.py`

## Dependencies
- AIAD-492
- AIAD-493
- AIAD-468
- AIAD-469
- AIAD-506

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): Review of PR 429 (finding 1, security): allow the host api.atlassian.com only for the URL that the factory builds for an access of kind oauth. The check of a site address that an Admin enters (API token path) must still refuse that host. Add a test: connect and PUT reject api.atlassian.com as the site address.
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Backend built in PR 433 against a fake Atlassian. The provider entry stays closed (enabled = False). Open: the checks with the registered app (confirmed values, revoke call, the enable flag). They wait for the app registration (AIAD-506). Added after the third review of PR 431: a replacement tells the Admin where to remove the old connection, because Atlassian has no confirmed revoke call (ADR-009 item 10). Added site rules: the projects and the sprint field belong to the stored site; a PUT that changes the site needs the projects of the new site.
- 2026-12-17 (orchestrator): Review of PR 433: APPROVE, four non-blocking findings. They are fixed in the follow-up pull request of branch fix/AIAD-507-site-choice-follow-ups: the PUT responses in the API document, an audit row when a sign-in removes the project selection, the UUID form of the cloud ID, and the traceability table without bytecode links. The site list also says for each site if the project selection stays (selectionKept), for the site choice of AIAD-508. Open for the step that enables Jira (AIAD-506): after a sign-in for another site, check with the registered app that the reconcile removes the rows of the old site (mass-delete guard).
- 2026-12-17 (orchestrator): Before jira is enabled: Atlassian requires an OAuth 2.0 (3LO) app that stores personal data to report the stored account IDs (POST https://api.atlassian.com/app/report-accounts/, default cycle 7 days) and to erase closed accounts. AIAD stores account IDs of assignees and authors (raw.record), no names or emails. The page does not say if an account ID alone counts. No report job exists. The Tech Lead decides.
