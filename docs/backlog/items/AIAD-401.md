---
key: AIAD-401
type: bug
title: Start-now keeps the retry wait of a failed import and answers 409 while
  an import runs
status: backlog
parent: AIAD-357
labels:
  - backend
  - risk:medium
estimate: S
rank: 2906
---
Environment: dev; commit 6750769 (AIAD-372, PR #280)

## Steps to reproduce
1. A first-import backfill fails with a rate limit or quota error; the worker puts it back as `queued` with `run_after = now() + delay` (`backend/src/aiad/sync/queue.py`, `_RETRY`).
2. An Admin calls the sync endpoint with `startNow: true` for that source.
3. Separately: while a backfill is running, a start-now request hits the enqueue conflict path and gets the "exists" outcome.

## Expected / Actual
Expected: start-now moves only a job that has not started yet (`attempts = 0`) and keeps the retry wait of a job that failed; a running import answers 409 "The import is already running." (REQ-092).
Actual: `_MOVE_WAITING` (`backend/src/aiad/sync/backfill.py`) moves every queued backfill, so start-now skips the retry backoff. The "exists" outcome answers 202 `{"queued": false}` instead of 409.

Fix direction: add `AND attempts = 0` to `_MOVE_WAITING` (optionally to the `app_requeue` policy USING in a new migration), return 409 for a job waiting to retry, map "exists" to 409, and add tests for both.

Severity: minor

Linked story: AIAD-372 review (PR #280, round 3, findings 1 and 2), requirement: REQ-092

## Log
- 2026-12-08 (orchestrator): created
