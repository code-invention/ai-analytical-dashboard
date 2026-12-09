---
key: AIAD-275
type: task
title: "Persist the worker request budget: wire on_budget to save_budget for the
  sync overview"
status: done
parent: AIAD-20
labels:
  - backend
  - risk:low
  - sprint-3
estimate: S
rank: 2913.5
---
## Goal
Gap found in AIAD-270: the worker builds one `RequestBudget` per tenant and source, but `on_budget` is not wired to `save_budget`, so worker runs do not update the budget row of the sync overview (REQ-011). Planner: write the brief and set the sprint.

## Areas likely touched
- `backend/src/aiad/sync/factories.py`
- `backend/tests/sync/`

## Acceptance checks
- Given a sync run that spends budget, when it ends, then the sync overview shows the remaining budget for that tenant and source.

## Dependencies
- AIAD-270

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (planner): rank 2913.5 applied by the sprint-3 planning (PR #327; the Tech Lead can move it): S, risk:low, closes the REQ-011 gap that no worker run writes app.source_budget
- 2026-12-09: ready -> in_progress
- 2026-12-09: in_progress -> in_review
- 2026-12-09: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/335
- 2026-12-09 (orchestrator): in_review -> done
