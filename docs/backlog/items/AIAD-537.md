---
key: AIAD-537
type: task
title: Show one row for each AIAD project with the figures of its linked apps as
  a dashboard widget
status: done
parent: AIAD-42
labels:
  - backend
  - frontend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/460
---
## Goal
The apps join at the project. A dashboard widget shows one row for each AIAD project that has a link to a source project, with the figures of its linked apps: the hours of the last 30 days (MOCO), the open and the overdue issues (Jira) and the open and the overdue tasks (Asana).

## Areas likely touched
- A migration for the joined view `curated.v_project_360`
- `backend/src/aiad/metrics/compiler.py`, `metrics/definitions.py`, `metrics/drilldown.py`
- `frontend/src/features/dashboards/catalog.ts`
- `docs/technical/`, `docs/user-guide.md`, `docs/api/openapi.yaml`

## Acceptance checks
- Given a MOCO project, a Jira project and an Asana project that link to the same AIAD project, then the widget shows one row for that project with the figures of the three apps (REQ-019).
- Given an AIAD project without a link to an app, then the figures of that app are empty in its row.
- Given an AIAD project without any link, then the widget has no row for it.
- Given a user without the Management role, or another tenant, then no row is visible (REQ-066).

## Dependencies
- AIAD-536

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Review round 2 of PR #460: APPROVE on 4df14d17. Round 1 was an APPROVE with four text and test findings, fixed in this PR. Three findings of round 2 that do not block go to AIAD-538: a test of its own for the 0073 downgrade, a unit test of the grouped_only rule, and the app-name mapping only for the records of project_overview.
- 2026-12-23 (main-session): in_review -> done
