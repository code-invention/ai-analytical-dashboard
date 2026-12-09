---
key: AIAD-192
type: task
title: Add sort, filter, group and paging to table widgets with TanStack Table
status: in_review
parent: AIAD-37
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3020
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/326
---
## Goal
Table widgets sort, filter, group and page client-side for small results and through the query API for large ones, and keep the global filters; an "Export CSV" button calls the export endpoint with the current state.

Brief: [docs/tasks/AIAD-192.md](../../tasks/AIAD-192.md) · Requirements: REQ-025, REQ-076 · Sprint: 3 · Branch: `feat/AIAD-192-table-widget-features`

## Areas likely touched
- `frontend/src/widgets/DataTable.tsx`, `DataTable.test.tsx`

## Acceptance checks
- Given a table, when I sort, filter, group or page, then it updates and keeps the global filters (REQ-025).
- Given only a keyboard, when I use the table controls, then all work (REQ-076).

## Dependencies
- AIAD-148
- AIAD-181

## Log
- 2026-11-10 (planner): created
- 2026-12-09: backlog -> in_progress
- 2026-12-09: in_progress -> in_review
