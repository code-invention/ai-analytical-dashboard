---
key: AIAD-141
type: task
title: Create curated revenue, revenue forecast, project margin and unbilled hours
status: backlog
parent: AIAD-31
labels:
  - backend
  - risk:high
estimate: M
rank: 1380
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/117
---
## Goal
`curated.agg_invoice_monthly` and the views `v_revenue`, `v_revenue_forecast`, `v_project_margin` (Management only; uses internal cost rates) and `v_unbilled_hours`.

Brief: [docs/tasks/AIAD-141.md](../../tasks/AIAD-141.md) · Requirements: REQ-019, REQ-053 · Sprint: none (parked; the Tech Lead closed sprint 2 without this task on 2026-12-09) · Branch: `feat/AIAD-141-curated-revenue-margin`

## Areas likely touched
- `backend/migrations/versions/0012_curated_revenue.py`
- `backend/tests/metrics/test_curated_revenue.py`

## Acceptance checks
- Given a user without Management, when it queries `v_project_margin`, then it gets no margin and no cost rates (REQ-019, REQ-053).
- Given synthetic invoices and planned billing, when the views are queried, then revenue and forecast match the expected values.

## Dependencies
- AIAD-140
- AIAD-133
- AIAD-265

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (orchestrator): ready -> backlog
- 2026-11-30 (orchestrator): Parked: blocked by MOCO scope (Management 2026-11-30). Invoices, planned billing and internal cost rates are not synced for now; revenue and margin metrics are deferred until the scope widens (Tech Lead decision 3a/3d). Draft PR #117 keeps the branch.
- 2026-11-30 (planner): blocked by MOCO scope (Management 2026-11-30). Dependency on the placeholder story AIAD-265 (Widen the MOCO sync scope) added, so promote cannot move it back to ready.
- 2026-12-01 (orchestrator): Tech Lead moved this task from sprint 1 to sprint 2 on 2026-12-01 while the MOCO scope is reduced. Draft PR #117 stays as it is.
- 2026-12-09 (orchestrator): Tech Lead closed sprint 2 without this task on 2026-12-09 (main session). The sprint-2 label is removed and no new sprint label is set: the task stays parked behind AIAD-265 (MOCO scope). The planner gives it a sprint when Management widens the scope. Draft PR #117 stays open.
