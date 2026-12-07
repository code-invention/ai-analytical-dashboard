---
key: AIAD-361
type: story
title: REQ-096 Connect TeamOS with Notion OAuth
status: backlog
parent: AIAD-363
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to connect TeamOS when I sign in to Notion and approve the access, so that I do not create an integration and copy a secret.

## Acceptance criteria
- Given step 1 for TeamOS with Notion OAuth in this release, when the dialog shows it, then it offers "Connect with Notion" first and "Use an API key instead".
- Given "Connect with Notion", when the Admin approves the access on the Notion page and selects the pages to share, then Notion sends the Admin back to step 2 of the same dialog, and the test runs (REQ-090).
- Given the request from AIAD to Notion, when AIAD asks for capabilities, then it asks to read content only, and it asks for no capability to insert or update content or comments (REQ-002, REQ-067).
- Given a return from Notion with a missing or wrong state value, or with a state value of another session or tenant, when AIAD receives it, then AIAD rejects it and saves nothing.
- Given an approval, when AIAD stores the tokens, then it stores them encrypted on the server for the tenant only (ADR-009 amendment), and the browser never receives them (REQ-068).
- Given an Admin who stops on the Notion page, when Notion sends the Admin back, then step 1 says that the Admin stopped the Notion connection and that AIAD saved nothing.
- Given a token that ends or that the Notion workspace revokes, when AIAD cannot refresh it, then the card shows "Sync failed" with the text that the Notion access ended and that the Admin must connect TeamOS again.
- Given the OAuth path, when the test passes, then steps 3 and 4 are the same as for the API key path (REQ-091, REQ-092).

## Notes
- Requirement: REQ-096 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Should (proposed, OQ-56). PRD reference: 4.1, A.2 (product phase: Notion public integration).
- **Stage:** 2, after the API key path (REQ-089).
- **Depends on:** an amendment of ADR-009 by the solution-architect for the storage and the refresh of OAuth tokens, and a registered Notion public integration with its client ID and secret in the app secrets of each environment (OQ-57). The build starts only after the amendment is approved.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-096], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
