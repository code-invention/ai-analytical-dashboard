---
key: AIAD-270
type: task
title: "Wire the sync worker: register sync.backfill and sync.incremental with
  per-source connector factories"
status: done
parent: AIAD-20
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1355
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/129
---
## Goal
The worker registers `sync.backfill` and `sync.incremental` with one `open_connector(tenant_id, source)` that builds the MOCO (with `load_areas`), Jira or TeamOS connector from the stored credentials and config; MOCO pages map into `core` after the raw write; a finished MOCO or Jira run queues `people.match`; the API test-connection call uses the same factories.

Brief: [docs/tasks/AIAD-270.md](../../tasks/AIAD-270.md) · Requirements: REQ-007, REQ-008, REQ-075, REQ-086, REQ-057, REQ-011 · Sprint: 1 · Branch: `feat/AIAD-270-sync-worker-wiring`

## Areas likely touched
- `backend/src/aiad/sync/factories.py` (new), `worker.py`, `main.py`, `admin/connectors.py`
- `backend/src/aiad/sync/backfill.py`, `sync/incremental.py`
- `backend/tests/sync/`

## Acceptance checks
- Given credentials and config for MOCO, Jira and TeamOS, when backfill and incremental jobs run through the worker, then each records a `success` run (REQ-007, REQ-008).
- Given missing or bad credentials or a bad area config, when the job runs, then it fails closed and sends no request.
- Given a successful MOCO or Jira run, when it ends, then one `people.match` job is queued for the tenant.

## Dependencies
- AIAD-138
- AIAD-269
- AIAD-266
- AIAD-137
- AIAD-131
- AIAD-136
- AIAD-139

## Log
- 2026-11-30 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
