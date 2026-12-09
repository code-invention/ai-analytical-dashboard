---
key: AIAD-452
type: task
title: "Drill-down: OpenAPI wording for the issue records and the aggregate lag,
  and a direct unit test of the drill-down allowlist"
status: backlog
parent: AIAD-40
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
Four small findings of the PR #370 review (AIAD-194, APPROVE on 5cc0f123). PR #370 merged without them (ea654b89).
1. Finding 1: the open-issue records (`resolved_at IS NULL`) cannot add up to `sprint_completion`, which uses the resolved issues of the latest sprint. Say in the OpenAPI description that the issue records explain `open_bugs` and `overdue_share` only. Assert `sum(is_overdue) / len(records) == overdue_share` in `test_req028_issues_match_the_delivery_health_kpi`.
2. Finding 2: the drill-down views (migration 0050) read live core tables and `now()`; the KPIs read refreshed aggregates (`agg_issue_daily`, `agg_hours_daily`). Between a sync and the end of its refresh, the records can differ from the KPI. Write this lag in the OpenAPI description. Optional: return the as-of date of the KPI.
3. Finding 5: no test reaches the allowlist and UUID branches of the drill-down itself (`backend/src/aiad/metrics/drilldown.py`, the `CompileError` branches near lines 109, 124 and 132), because `compile_query` and Pydantic refuse those inputs first. Add a unit test that calls `drilldown.build` directly with an unmapped dimension, or remove the branches that cannot be reached.
4. Finding 6: the OpenAPI text "the open issues of the selected project" is incomplete. Without a dimension, the route returns all open issues of the tenant. Use "the open issues (of the selected project when the query has the project dimension)".

Source: PR #370 review, findings 1, 2, 5 and 6 (non-blocking and nits). Requirements: REQ-028 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `docs/api/openapi.yaml` (drill-down path)
- `backend/src/aiad/metrics/drilldown.py`, the drill-down tests of AIAD-194

## Acceptance checks
- Given the drill-down OpenAPI text, then it names the KPIs that the issue records explain, the lag against the aggregates, and the scope without a dimension (REQ-028).
- Given an unmapped dimension, when `drilldown.build` runs, then it refuses the input (REQ-028).

## Dependencies
- AIAD-194

## Log
- 2026-12-09 (planner): created from the PR #370 review (findings 1, 2, 5 and 6)
