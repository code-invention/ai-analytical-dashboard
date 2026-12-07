---
key: AIAD-362
type: story
title: REQ-097 Connect Jira and HubSpot with OAuth
status: backlog
parent: AIAD-351
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to connect Jira and HubSpot when I sign in to the provider, so that I do not create and copy tokens.

## Acceptance criteria
- Given step 1 for Jira or HubSpot with OAuth in this release, when the dialog shows it, then it offers "Connect with Jira" or "Connect with HubSpot" first and "Use an API key instead".
- Given the request from AIAD to the provider, when AIAD asks for scopes, then it asks only for the read scopes that REQ-004 or REQ-006 needs.
- Given the provider sign-in, when the provider asks for an account, then the help text tells the Admin to sign in as the AIAD service user of the tenant (OQ-52).
- Given the Jira or HubSpot OAuth path, when it runs, then the state, storage, stop and token-end criteria of REQ-096 apply in the same way.

## Notes
- Requirement: REQ-097 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Could (proposed, OQ-56). PRD reference: 4.1, A.2 (product phase: Atlassian OAuth app, HubSpot public app).
- **Status:** Deferred (stage 3). **Reason:** Tech Lead decision, 2026-12-07: "Jira and HubSpot OAuth come later". Not part of the v1 acceptance until the decision changes. Until then, Jira and HubSpot use the API key path (REQ-089).
- **Depends on:** the ADR-009 amendment of REQ-096, an Atlassian OAuth 2.0 app and a HubSpot public app (OQ-57).
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-097], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
