---
key: AIAD-360
type: story
title: REQ-095 Manage a connected data source
status: backlog
parent: AIAD-363
labels:
  - frontend
  - backend
  - risk:high
---
As an Admin, I want to check, change, pause or remove the connection of a source from its card, so that I keep the source working without technical help.

## Acceptance criteria
- Given a "Connected" or "Sync failed" card, when the Admin selects "Manage", then AIAD shows the status, the last successful sync, the recent runs with their results and the last error (REQ-058), and the actions "Test again", "Replace access", "Change what to sync", "Pause sync" or "Resume sync", and "Remove access".
- Given "Test again", when the Admin selects it, then AIAD runs the test of REQ-090 with the stored access and shows the result.
- Given "Replace access", when the Admin enters new access, then AIAD tests it first and replaces the stored access only after the test passes. Until then, AIAD uses the old access.
- Given "Change what to sync", when the Admin opens it, then it shows step 3 (REQ-091) with the current selection and the warning about data that AIAD removes.
- Given "Pause sync", when the Admin confirms it, then AIAD queues no import, sync or reconciliation for the source until "Resume sync", keeps the stored data and the access, and the card says "Sync paused".
- Given "Remove access", when the Admin confirms a plain-language warning, then AIAD deletes the stored access, queues no more runs for the source, and the card shows "Not connected". What happens to the stored data follows OQ-53 (proposed: the data stays, and the warning says so).
- Given any action that changes the connection, when AIAD saves it, then the audit log records it (REQ-002).

## Notes
- Requirement: REQ-095 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-095], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
