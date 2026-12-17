---
key: AIAD-362
type: story
title: REQ-097 Connect Jira and HubSpot with OAuth
status: backlog
parent: AIAD-363
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to connect Jira and HubSpot when I sign in to the provider, so that I do not create and copy tokens.

## Acceptance criteria
- Given step 1 for Jira or HubSpot in an environment that has the app settings of the provider, when the dialog shows it, then it offers "Connect with Jira" or "Connect with HubSpot" first and "Use an API key instead". Given an environment without these settings, when the dialog shows step 1, then it shows the API key fields only.
- Given the request from AIAD to the provider, when AIAD asks for scopes, then it asks only for the read scopes that the sync of REQ-004 or REQ-006 needs. For HubSpot these are the scopes for owners, companies and deals (decision D6, OQ-58).
- Given the provider sign-in, when the dialog shows the sign-in button, then the help text says: "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." (decision D2, OQ-58; it replaces the "service user only" text of OQ-52 a).
- Given the Jira or HubSpot OAuth path, when it runs, then the state, storage, stop and token-end criteria of REQ-096 apply in the same way.
- Given an approved Jira sign-in that covers one Jira site, when the Admin returns to the dialog, then AIAD uses that site and shows its address. The Admin types no site address, no email and no token.
- Given an approved Jira sign-in that covers two or more Jira sites, when the Admin returns to the dialog, then step 2 asks the Admin to select one site before the test runs.
- Given a Jira source with an OAuth access, when the sync runs, then it brings the same data as with an API token: issues, status changes, sprints and the selected projects (REQ-004, REQ-010).
- Given a Jira source with an OAuth access, when the AI agent calls the Jira live lookup, then the lookup answers as with an API token (REQ-039).
- Given step 1 for Jira, when the dialog shows the sign-in button, then the help text says that the Atlassian page shows a note that Atlassian did not review the app.
- Given a Jira access that AIAD did not use for 90 days (for example a paused source), when the next run starts, then the card shows "Sync failed" with the text "The Jira access ended. Connect Jira again."
- Given step 1 for HubSpot, when the dialog shows the sign-in button, then the help text names the HubSpot role that the Admin needs (super admin, or a user with "HubSpot Marketplace access").
- Given a HubSpot source with an OAuth access, when the AI agent calls the HubSpot live lookup, then the lookup answers "The source is not available." (decision D6, OQ-58).
- Given an access token that the provider ends after 30 or 60 minutes, when a sync, a first import, a connection test or a list in the dialog needs the access, then AIAD gets a new token without an action of the Admin. A first import that runs longer than the life of one token finishes.

## Notes
- Requirement: REQ-097 in docs/requirements.md (user story). Added 2026-12-07; changed 2026-12-17 (Tech Lead, main session): no longer deferred, new criteria.
- Priority: Should (proposed, OQ-59; Could until 2026-12-17). PRD reference: 4.1, A.2 (product phase: Atlassian OAuth app, HubSpot public app).
- **Depends on:** ADR-009 Amendment 2026-12-17 (AIAD-511), an Atlassian OAuth 2.0 (3LO) app (AIAD-506) and a HubSpot app (AIAD-504).
- Tasks: AIAD-491, AIAD-492, AIAD-493 and AIAD-494 (shared OAuth module and dialog), AIAD-505 (HubSpot), AIAD-507 and AIAD-508 (Jira). Briefs in docs/tasks/.

## Definition of done
Tests tagged [REQ-097], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
- 2026-12-17 (main-session): Tech Lead 2026-12-17 (main session): REQ-097 is no longer deferred (design document, decision D4; OQ-58). The story text follows docs/requirements.md. Tasks: AIAD-491 to AIAD-494, AIAD-505, AIAD-507, AIAD-508; external items AIAD-504 and AIAD-506.
