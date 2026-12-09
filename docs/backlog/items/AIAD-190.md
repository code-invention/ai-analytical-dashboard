---
key: AIAD-190
type: task
title: Sync GitHub repositories, pull requests and commits through the connector
  contract (Could, if confirmed)
status: backlog
parent: AIAD-57
labels:
  - backend
  - risk:high
estimate: M
rank: 3400
---
## Goal
A `connectors/github` module implements the contract for repositories, pull requests and commits with the fields decided in OQ-29.

Brief: [docs/tasks/AIAD-190.md](../../tasks/AIAD-190.md) · Requirements: REQ-045, REQ-058 · Sprint: 2 · Branch: `feat/AIAD-190-github-activity-connector`

## Areas likely touched
- `backend/src/aiad/connectors/github/*`
- migration for the tables
- `backend/tests/connectors/github/test_github.py`

## Acceptance checks
- Given GitHub access, when the connector runs, then repositories, PRs and commits are stored and the run shows in the sync overview (REQ-045, REQ-058).
- Every new table has `tenant_id`, RLS enabled and forced, and policies per role; the tenant isolation suite covers it (REQ-066).
- The PII inventory in `docs/architecture.md` lists the stored PR and commit author fields.

## Dependencies
- AIAD-188
- AIAD-130
- AIAD-128

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:high, RLS and PII checks added (PR #6 review round 3)
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: Q7: moved to sprint 3 (rank 3400).
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: the GitHub connector is not needed now. The item leaves sprint 3 (label removed) and stays in the backlog behind AIAD-188.
