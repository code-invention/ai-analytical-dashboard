---
key: AIAD-533
type: task
title: Show open, completed and overdue Asana tasks per project as dashboard widgets
status: done
parent: AIAD-488
labels:
  - backend
  - frontend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/456
---
## Goal
Management sees the Asana work in dashboard widgets: for each Asana project the number of open, completed and overdue tasks, and the totals as figures. This brings Asana to the level of Jira.

## Areas likely touched
- A migration: the view `curated.v_task_status` (one row per project, counts only)
- `backend/src/aiad/metrics/compiler.py`, `metrics/definitions.py`
- `frontend/src/features/dashboards/catalog.ts`, `connectorRule.ts`, the strings
- `docs/technical/`

## Acceptance checks
- Given tasks of two Asana projects, then the table shows one row for each project with the open, completed and overdue counts (REQ-019, REQ-024).
- Given an open task with a due date before today, then it counts as overdue.
- Given no Asana connection, then the Asana widgets are not offered.
- Given a user without the Management role, then the view gives no row.

## Dependencies
- AIAD-532

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Review of b62f19d3: APPROVE. The reviewer raised the risk to risk:high (migration 0069 adds a curated view that relies on RLS). Non-blocking findings 1 to 4 go into AIAD-534 as a follow-up section.
- 2026-12-23 (main-session): in_review -> done
