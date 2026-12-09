---
key: AIAD-401
type: bug
title: Start-now skips the retry wait of a failed import and answers 202 while
  an import runs
status: backlog
parent: AIAD-357
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: S
rank: 2906.5
---
Environment: dev; commit 6750769 (AIAD-372, PR #280)

## Steps to reproduce
1. A first-import backfill fails with a rate limit or quota error; the worker puts it back as `queued` with `run_after = now() + delay` (`backend/src/aiad/sync/queue.py`, `_RETRY`).
2. An Admin calls the sync endpoint with `startNow: true` for that source.
3. Separately: while a backfill is running, a start-now request hits the enqueue conflict path and gets the "exists" outcome.

## Expected / Actual
Expected: start-now moves only a job that has not started yet (`attempts = 0`) and keeps the retry wait of a job that failed; a running import answers 409 "The import is already running." (REQ-092).
Actual: `_MOVE_WAITING` (`backend/src/aiad/sync/backfill.py`) moves every queued backfill, so start-now skips the retry backoff. The "exists" outcome answers 202 `{"queued": false}` instead of 409.

Fix direction: add `AND attempts = 0` to `_MOVE_WAITING`, return 409 for a job waiting to retry, map "exists" to 409, and add tests for both. The fix adds no migration: the `app_requeue` policy stays as it is (planner 2026-12-08, PR #282 review finding 3). If the engineer finds that the fix needs a migration, relabel the item and the PR `risk:high` before the PR opens (CLAUDE.md: data migrations are high risk).

Severity: minor

Linked story: AIAD-357 (from the AIAD-372 review, PR #280 round 3, findings 1 and 2), requirement: REQ-092

Planning (2026-12-09): brief `docs/tasks/AIAD-401.md` · ≈120 lines · ≈0.5M tokens · label `sprint-3` and rank 2906.5 are a proposal of the sprint-3 planning; the Tech Lead decides. The fix adds an outcome `retry_waiting` (409 "The import failed and starts again soon.") and maps `exists` to 409 "The import is already running.". Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/src/aiad/sync/backfill.py`: `_MOVE_WAITING` gets `AND attempts = 0`; a new start-now outcome `retry_waiting`.
- `backend/src/aiad/admin/connectors.py`: the `startNow` branch of the sync endpoint answers 409 for `retry_waiting` and `exists`.
- `docs/api/openapi.yaml`: the 409 of `POST /api/admin/connectors/{source}/sync` (about line 1011).
- `backend/tests/admin/test_first_import.py`, `backend/tests/sync/test_backfill.py`.

## Dependencies
- None.

## Log
- 2026-12-08 (orchestrator): created
- 2026-12-08 (planner): title states the bug; linked story AIAD-357; no migration in the fix, so risk:medium stays (PR #282 review findings 1 to 3); rank 2906 -> 2906.5 (tie with AIAD-387)
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning; the Tech Lead decides
