---
key: AIAD-359
type: story
title: REQ-094 Create the standard dashboards after the first import
status: backlog
parent: AIAD-351
labels:
  - backend
  - risk:medium
---
As a Management user, I want the standard dashboards to be there after the first data arrives, so that I can use AIAD without a setup step by IT Operations.

## Acceptance criteria
- Given a tenant without the prebuilt dashboards (Management Overview, Capacity and Delivery), when the first import of any source of the tenant ends with success, then AIAD creates the two dashboards for the tenant within 10 minutes (proposed) and shares them with the Management users of the tenant.
- Given a tenant that already has a prebuilt dashboard, when a later import ends, then AIAD does not create it again, does not reset it and does not make a copy, and its address stays the same.
- Given a Management user who signs in for the first time after the creation, when the user opens the dashboard list, then the user sees the prebuilt dashboards as shared with them.
- Given a creation that fails, when an Admin opens the Data sources page, then the page says that AIAD could not create the standard dashboards and offers "Try again".
- Given the automatic creation, when it runs, then no IT Operations step and no command line step is needed.

## Notes
- Requirement: REQ-094 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.5, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-094], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
