---
key: AIAD-273
type: task
title: "Finish a sync run that yields no final page: clear the stale cursor and
  run finish_run"
status: done
parent: AIAD-20
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/134
---
## Goal
After AIAD-270, `finish_run` runs only in the transaction of the page with no next cursor. A MOCO run that yields no page (the cursor's area and all later areas are off, or all areas are off) is marked `success`, skips `map_deferred_time_entries` and `people.match`, and keeps its stale cursor, so every later run of that job type is a no-op. From the AIAD-270 re-review, new finding 2.

## Areas likely touched
- `backend/src/aiad/sync/backfill.py`, `sync/incremental.py`, `connectors/moco/connector.py`
- `backend/tests/sync/`

## Acceptance checks
- Given a stored cursor and a run that yields no page, when the run ends, then the cursor is cleared and `finish_run` runs in one transaction.

## Dependencies
- AIAD-270

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (backend-engineer): backlog -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
