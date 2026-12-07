---
key: AIAD-325
type: task
title: "Lay out the Management Overview like dashboard template A: KPI row,
  chart split and table"
status: done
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
The Management Overview reads like template A: a page header ("Management Overview", freshness meta, the range control), a first row of three KPI stat cards, then the per-team bar charts in a 2/3 + 1/3 split, then the per-person bar charts, then Delivery health as a full-width table. When the Jira connector is not enabled for the tenant, the page hides Delivery health. Today the widgets sit in the JSON order (three KPIs of width 4, four bar charts of width 6, Delivery health as a full-width table at the end) without this structure.

Brief: [docs/tasks/AIAD-325.md](../../tasks/AIAD-325.md) · Requirements: REQ-029, REQ-071, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-325-overview-layout`

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/management_overview.json`, its backend test, `frontend/src/routes/dashboards/overview.tsx`, `frontend/src/routes/dashboards/overview.test.tsx`, `frontend/e2e/overview.spec.ts` (if order-based selectors change), new `frontend/e2e/screens/aiad-325.spec.ts`. The Jira and HubSpot hide rule comes from AIAD-335 (`connectorRule.ts`, `DashboardView`); this task adds no rule of its own.

## Acceptance checks
- Given the prebuilt JSON, when the backend test validates it, then the KPI widgets (Hours, Billable ratio, Deals all stages) come first with width 4 each, every later row sums to 12, Delivery health is the last widget with width 12, and no widget `type` changed (REQ-029).
- Given the Overview page with mocked query results, when it opens at 1280 px, then the KPI row, the 2/3 + 1/3 row of the per-team bar charts and the row of the per-person bar charts match frame A, and Delivery health shows as the full-width table in the last row when `/api/freshness` lists `jira` (REQ-029).
- Given a mocked `/api/freshness` without a `jira` entry, when the Overview opens, then Delivery health is not in the page (no card, no "No data yet"), and the other rows keep their layout (REQ-029).
- Given a mocked `/api/freshness` without a `hubspot` entry, and also while `/api/freshness` loads or fails, when the Overview opens, then the "Deals, all stages" KPI is not in the page (no card, no "No data yet"), and Hours and Billable ratio keep their place and width in the KPI row (REQ-029).

## Dependencies
- AIAD-322
- AIAD-323
- AIAD-335

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: board screenshot file; three KPIs, Delivery health stays a full-width table and is hidden when the Jira connector is not enabled (Tech Lead, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: hide the HubSpot-based widgets (Deals) when the HubSpot connector is not enabled; three KPIs and the full-width Delivery health table hidden without Jira confirmed (Tech Lead decision 2026-12-04, relayed by the Orchestrator; docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (planner): Moved back to backlog: now depends on AIAD-335, which builds the Jira and HubSpot hide rule in DashboardView (widget sources from the dashboard API; Tech Lead decision 2026-12-04, relayed by the Orchestrator). The brief drops its own rule and the useDashboardQuery change; promote moves it to ready when AIAD-335 is done.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review (https://github.com/code-invention/ai-analytical-dashboard/pull/243)
- 2026-12-04 (orchestrator): Orchestrator decision 2026-12-04: row 2 is Billable ratio per team (w4) then Hours per team (w8), not the brief's order. Reason: with HubSpot off, the AIAD-335 rule hides Deals and verticalCompactor in DashboardGrid.tsx re-packs the grid, which pulled the w4 chart into the empty KPI columns 8-11 (Done-when 4). The swap keeps Done-when 4 with JSON layout values only. Deviation from frame A is reported to the Tech Lead. A general fix for compaction after hidden widgets is out of scope.
- 2026-12-04 (orchestrator): in_review -> done
