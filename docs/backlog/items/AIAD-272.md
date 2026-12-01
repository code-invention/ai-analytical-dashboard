---
key: AIAD-272
type: task
title: Record a failed app.sync_run row when the connector setup fails before
  the run starts
status: done
parent: AIAD-20
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/140
---
## Goal
Setup failures (no credentials, undecryptable credential, bad area config, bad base URL) raise in `open_connector` before `record_run`, so no `app.sync_run` row is written. The Admin sync-runs view (REQ-058) and the failed-sync alert (architecture §9) do not see a revoked or broken credential; only `app.job.last_error` records it. From the AIAD-270 review, finding 8.

## Areas likely touched
- `backend/src/aiad/sync/factories.py`, `sync/backfill.py`, `sync/incremental.py`
- `backend/tests/sync/`

## Acceptance checks
- Given a bad or missing credential, when a sync job runs, then a `failed` sync_run row with the error class only is written and no request is sent (REQ-058).

## Dependencies
- AIAD-273
- AIAD-270

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): added dependency AIAD-273 (follow-up from the AIAD-270 reviews)
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
