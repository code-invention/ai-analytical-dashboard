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
The Management Overview reads like template A: a page header ("Management Overview", freshness meta, the range control), a first row of KPI stat cards (three, or four if Delivery health can become a KPI without a spec change), then the per-team bar charts in a 2/3 + 1/3 split, then the per-person bar charts. Today the widgets sit in the JSON order (three KPIs of width 4, four bar charts of width 6, Delivery health as a full-width table at the end) without this structure.

Brief: [docs/tasks/AIAD-325.md](../../tasks/AIAD-325.md) · Requirements: REQ-029, REQ-071, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-325-overview-layout`

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/management_overview.json`, its backend test, `frontend/src/routes/dashboards/overview.tsx`, `frontend/src/routes/dashboards/overview.test.tsx`, `frontend/e2e/overview.spec.ts` (if order-based selectors change), new `frontend/e2e/screens/aiad-325.spec.ts`.

## Acceptance checks
- Given the prebuilt JSON, when the backend test validates it, then the KPI widgets (Hours, Billable ratio, Deals all stages, and Delivery health only if it became a KPI) come first and their widths sum to 12, every later row sums to 12, and only Delivery health may have a changed `type` (REQ-029).
- Given the Overview page with mocked query results, when it opens at 1280 px, then the KPI row, the 2/3 + 1/3 row of the per-team bar charts and the row of the per-person bar charts match frame A, and Delivery health shows as a KPI in row 1 or as the full-width table in the last row (REQ-029).

## Dependencies
- AIAD-322
- AIAD-323

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
