---
key: AIAD-181
type: task
title: Add global date range and client filters to every dashboard
status: done
parent: AIAD-39
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2310
---
## Goal
A filter bar sets date range and client for all widgets of a dashboard through one batched `POST /api/query`; a widget that cannot apply a filter shows the note "Filter does not apply".

Brief: [docs/tasks/AIAD-181.md](../../tasks/AIAD-181.md) · Requirements: REQ-027 · Sprint: 2 · Branch: `feat/AIAD-181-global-date-client-filters`

## Areas likely touched
- `frontend/src/features/dashboards/FilterBar.tsx`, `dashboards/useDashboardQuery.ts`
- tests next to the components

## Acceptance checks
- Given a date range, when set, then every widget with a date dimension applies it (REQ-027).
- Given `filter_not_applicable` from the API, when shown, then the widget displays the note in text.

## Dependencies
- AIAD-179
- AIAD-147

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03: ready -> in_progress
- 2026-12-03: in_progress -> in_review (PR https://github.com/code-invention/ai-analytical-dashboard/pull/186)
- 2026-12-03 (orchestrator): in_review -> done
