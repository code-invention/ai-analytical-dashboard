---
key: AIAD-534
type: task
title: Show MOCO absences and TeamOS projects as dashboard widgets
status: done
parent: AIAD-31
labels:
  - backend
  - frontend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/457
---
## Goal
Management sees two more kinds of stored data in dashboard widgets. MOCO absences: the absence days for each person and team in the period of the dashboard. TeamOS projects: the number of projects, and the projects for each client. Today AIAD stores both and shows neither in a widget.

## Areas likely touched
- A migration: the views `curated.v_absence_daily` and `curated.v_source_project`
- `backend/src/aiad/metrics/compiler.py` (a metric names its own view), `metrics/definitions.py`
- `frontend/src/features/dashboards/catalog.ts`, the strings
- `docs/technical/`

## Acceptance checks
- Given absences of two persons in the period, then the widget shows the absence days for each person, and the total as a figure (REQ-019, REQ-024, REQ-027).
- Given TeamOS projects of two clients, then the widget shows the number of projects for each client.
- The hours figures do not change.
- Given a user without the Management role, then the views give no row.

## Dependencies
- None.

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Review of f5712e5e: APPROVE. Non-blocking findings 1 to 3 go into AIAD-535 as a follow-up section (the route through agg_capacity_daily in the docs, a REVOKE of the absence views from aiad_ai, the absence donut per person only).
- 2026-12-23 (main-session): in_review -> done
