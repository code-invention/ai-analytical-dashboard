---
key: AIAD-414
type: task
title: Test the cause-chain walk of the sync run error class and store the same
  class in the job queue
status: ready
parent: AIAD-365
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: S
rank: 2912
---
## Goal
Tests prove that the cause-chain walk of `error_class` always ends and stores the correct class. The walk stops at an exception that it saw before, not after a fixed number of steps. The worker writes the same class to `app.job.last_error` as to `app.sync_run.error`.

Brief: [docs/tasks/AIAD-414.md](../../tasks/AIAD-414.md) · Requirements: REQ-088, REQ-058, REQ-077 · Risk: risk:medium (it changes the job queue error writer of every sync job) · Estimate: S · Sprint: not planned (rank 2912) · Branch: `fix/AIAD-414-error-class-walk` · Approx. lines: 100 · Tokens: ≈0.5M

Source: PR #291 review (head b1418ad), findings 1, 2 and 3.

## Areas likely touched
- `backend/src/aiad/sync/runs.py` (`error_class`, about lines 28-40)
- `backend/src/aiad/sync/worker.py` (about line 113)
- `backend/tests/sync/test_runs.py`, `backend/tests/sync/test_worker.py`

## Acceptance checks
- Given a 404 `HTTPStatusError` wrapped in a `RuntimeError`, then the run stores `RuntimeError` (REQ-058).
- Given a two-element `__cause__` cycle, then the walk ends and stores the outer class name (REQ-058).
- Given a 401 wrapped six levels deep, then the run stores `SourceAccessRejected` (REQ-088).
- Given a job that fails with a 401 `HTTPStatusError`, then `app.job.last_error` is `SourceAccessRejected` (REQ-077: a class name only).
- End-to-end check: `cd backend && uv run pytest -q tests/sync/test_runs.py tests/sync/test_worker.py`

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): backlog -> ready
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning (docs/plan.md counted it in sprint 3); the Tech Lead decides
