---
key: AIAD-269
type: task
title: Pass the high-water mark of the last successful sync run as since to the
  MOCO, Jira and TeamOS incremental syncs
status: done
parent: AIAD-20
labels:
  - backend
  - risk:medium
  - sprint-1
estimate: M
rank: 1352
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/128
---
## Goal
`run_incremental` passes `since` = start of the last successful backfill or incremental run of the tenant and source minus a 10-minute safety margin (read from `app.sync_run`) to `Connector.incremental(cursor, since)`; the MOCO, Jira and TeamOS connectors read changes from `since` on. With no successful run, each connector keeps its default window. From AIAD-138 decision 2, option (b) (Tech Lead 2026-11-30).

Brief: [docs/tasks/AIAD-269.md](../../tasks/AIAD-269.md) · Requirements: REQ-008, REQ-075, REQ-015 · Sprint: 1 · Branch: `feat/AIAD-269-incremental-since-high-water-mark`

## Areas likely touched
- `backend/src/aiad/sync/contract.py`, `sync/incremental.py`
- `backend/src/aiad/connectors/{moco,jira,teamos}/connector.py`
- `backend/tests/sync/test_incremental.py`, `backend/tests/connectors/`

## Acceptance checks
- Given a successful run at T and a failed run after it, when the next incremental starts, then each connector receives `since = T - 10 min` (REQ-075).
- Given no successful run, when the incremental runs, then each connector uses its default window.
- Given `since`, when the Jira incremental runs, then the JQL uses a relative minute clause (no time-zone dependence).

## Dependencies
- AIAD-138
- AIAD-266

## Blocks
- AIAD-270 (worker wiring)

## Log
- 2026-11-30 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
