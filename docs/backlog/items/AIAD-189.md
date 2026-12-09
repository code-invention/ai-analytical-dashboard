---
key: AIAD-189
type: task
title: Sync Claude usage and cost data through the connector contract (Could, if
  confirmed)
status: backlog
parent: AIAD-56
labels:
  - backend
  - risk:high
estimate: M
rank: 3390
---
## Goal
A `connectors/claude` module implements the contract for usage and cost at the grain decided in OQ-29 and shows its runs in `app.sync_run`.

Brief: [docs/tasks/AIAD-189.md](../../tasks/AIAD-189.md) · Requirements: REQ-044, REQ-058 · Sprint: 2 · Branch: `feat/AIAD-189-claude-usage-connector`

## Areas likely touched
- `backend/src/aiad/connectors/claude/*`
- migration for the usage table
- `backend/tests/connectors/claude/test_claude.py`

## Acceptance checks
- Given Claude access, when the connector runs, then usage and cost rows exist and a sync run row shows the result (REQ-044, REQ-058).
- Every new table has `tenant_id`, RLS enabled and forced, and policies per role; the tenant isolation suite covers it (REQ-066).

## Dependencies
- AIAD-188
- AIAD-130
- AIAD-128

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:high, RLS and PII checks added (PR #6 review round 3)
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: Q7: moved to sprint 3 (rank 3390).
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: the Claude connector is not needed now. The item leaves sprint 3 (label removed) and stays in the backlog behind AIAD-188.
