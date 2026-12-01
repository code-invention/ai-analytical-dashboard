---
key: AIAD-201
type: task
title: Add the sync overview API with status, last run, duration, counts and
  errors per connector
status: backlog
parent: AIAD-70
labels:
  - backend
  - risk:low
  - sprint-3
estimate: S
rank: 3110
---
## Goal
`GET /api/admin/connectors` adds status, last run time, duration, record counts per entity, request budget and last error per connector; `GET /api/admin/sync-runs?source=&limit=` lists recent runs.

Brief: [docs/tasks/AIAD-201.md](../../tasks/AIAD-201.md) · Requirements: REQ-058, REQ-007, REQ-011 · Sprint: 3 · Branch: `feat/AIAD-201-sync-overview-api`

## Areas likely touched
- `backend/src/aiad/admin/sync_overview.py`
- `backend/tests/admin/test_sync_overview.py`

## Acceptance checks
- Given a failed run, when the overview loads, then the connector shows the error message without secrets (REQ-058).
- Given a connector, when its history is requested, then recent runs return with results.

## Dependencies
- AIAD-275
- AIAD-138

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): added dependency AIAD-275 (follow-up from the AIAD-270 reviews)
