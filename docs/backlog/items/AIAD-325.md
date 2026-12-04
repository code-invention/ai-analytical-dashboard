---
key: AIAD-325
type: task
title: "Lay out the Management Overview like dashboard template A: KPI row,
  chart split and table"
status: backlog
parent: AIAD-41
labels:
  - frontend
  - backend
  - risk:low
  - sprint-2
estimate: S
rank: 2131
---
## Goal
The Management Overview reads like template A: a page header ("Management Overview", freshness meta, the range control), a row of KPI stat cards at the top, then charts in a 2/3 + 1/3 split, then the per-person and per-team tables. Today the prebuilt widgets sit in the order of the JSON file without this structure.

Brief: [docs/tasks/AIAD-325.md](../../tasks/AIAD-325.md) · Requirements: REQ-029, REQ-071, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-325-overview-layout`

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/management_overview.json`, its backend test, `frontend/src/routes/dashboards/overview.tsx`, `frontend/src/routes/dashboards/overview.test.tsx`, `frontend/e2e/overview.spec.ts` (if order-based selectors change), new `frontend/e2e/screens/aiad-325.spec.ts`.

## Acceptance checks
- Given the prebuilt JSON, when the backend test validates it, then every widget has a layout inside 12 columns, no two widgets overlap, and the four KPIs are in row 1 (REQ-029).
- Given the Overview page with mocked query results, when it opens at 1280 px, then the KPI row, the 2/3 + 1/3 chart row and the tables match frame A (REQ-029).

## Dependencies
- AIAD-322
- AIAD-323

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
