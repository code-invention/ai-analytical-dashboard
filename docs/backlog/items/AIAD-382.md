---
key: AIAD-382
type: task
title: "Build the Manage panel of a data source: runs, last error and the actions"
status: backlog
parent: AIAD-360
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: M
rank: 2902
---
## Goal
"Manage" on a "Connected" or "Sync failed" card shows the status, the last successful sync, the recent runs, the last error and the actions "Test again", "Replace access", "Change what to sync", "Pause sync" or "Resume sync", and "Remove access".

Brief: [docs/tasks/AIAD-382.md](../../tasks/AIAD-382.md) · Requirements: REQ-095, REQ-058, REQ-091, REQ-009, REQ-076 · Risk: risk:medium · Estimate: M · Sprint: 3 (rank 2902) · Branch: `feat/AIAD-382-manage-panel` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- See the brief.

## Acceptance checks
- Given a connected source, then "Manage" shows the runs and the last error (REQ-095, REQ-058).
- Given "Replace access" with a failing key, then the old access stays and the message shows (REQ-095).
- Given "Pause sync", then the card says "Sync paused" and stays "Connected" (REQ-095).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-381
- AIAD-374
- AIAD-201
- AIAD-352

## Log
- 2026-12-07 (planner): created
