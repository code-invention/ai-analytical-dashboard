---
key: AIAD-141
type: task
title: Create curated revenue, revenue forecast, project margin and unbilled hours
status: in_progress
parent: AIAD-31
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1380
---
## Goal
`curated.agg_invoice_monthly` and the views `v_revenue`, `v_revenue_forecast`, `v_project_margin` (Management only; uses internal cost rates) and `v_unbilled_hours`.

Brief: [docs/tasks/AIAD-141.md](../../tasks/AIAD-141.md) · Requirements: REQ-019, REQ-053 · Sprint: 1 · Branch: `feat/AIAD-141-curated-revenue-margin`

## Areas likely touched
- `backend/migrations/versions/0012_curated_revenue.py`
- `backend/tests/metrics/test_curated_revenue.py`

## Acceptance checks
- Given a user without Management, when it queries `v_project_margin`, then it gets no margin and no cost rates (REQ-019, REQ-053).
- Given synthetic invoices and planned billing, when the views are queried, then revenue and forecast match the expected values.

## Dependencies
- AIAD-140
- AIAD-133

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (backend-engineer): ready -> in_progress
