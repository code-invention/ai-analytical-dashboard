---
key: AIAD-536
type: task
title: Show the Asana tasks of the linked projects and the deal stage names on
  the client page
status: done
parent: AIAD-42
labels:
  - backend
  - frontend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/459
---
## Goal
The client page joins one more app. It shows the Asana tasks of the Asana projects that link to the projects of the client: the open, the overdue and the completed tasks for each project. The deals part shows the name of each deal stage, not its HubSpot ID.

The hours of MOCO stay off the client page: the Tech Lead took the MOCO part off the page on 2026-12-15, because MOCO has no client records in AIAD. To bring the hours back is a decision of the Tech Lead.

## Areas likely touched
- `backend/src/aiad/dashboards/client360.py`, a migration for the task view and the deal view
- `frontend/src/features/client360/`
- `docs/api/openapi.yaml`, `docs/technical/`, `docs/user-guide.md`

## Acceptance checks
- Given a client with a linked Asana project, then the client page shows the open, completed and overdue tasks of that project (REQ-030, REQ-098).
- Given a client without a linked Asana project, then the Asana part says that no record is linked.
- Given a tenant without an Asana connection, then the page shows no Asana part.
- Given a deal with a stage name, then the deals part shows the name of the stage.
- Given a user without the Management role, or another tenant, then no row is visible.

## Dependencies
- AIAD-533
- AIAD-535

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): Scope made smaller (main session): the client page gets the Asana tasks and the deal stage names. The joined project widget moves to AIAD-537. The MOCO hours stay off the client page until the Tech Lead decides (decision of 2026-12-15).
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Review round 2 of PR #459: APPROVE on bd6d873b. Round 1 asked for one change: the header figure Open tasks counted a task of two linked Asana projects twice. Fix: the API gives tasks.totals with a count of distinct tasks. Two findings that do not block go to AIAD-537: a test of the 0072 downgrade, and the estimate of the brief.
- 2026-12-23 (main-session): in_review -> done
