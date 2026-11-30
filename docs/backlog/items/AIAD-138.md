---
key: AIAD-138
type: task
title: Schedule hourly incremental syncs from the last successful cursor
status: ready
parent: AIAD-20
labels:
  - backend
  - risk:low
  - sprint-1
estimate: S
rank: 1350
---
## Goal
The scheduler queues one high-lane incremental job per enabled connector every `SYNC_POLL_INTERVAL_MINUTES` after its backfill finished; a failed run keeps the last successful cursor and records the failure.

Brief: [docs/tasks/AIAD-138.md](../../tasks/AIAD-138.md) · Requirements: REQ-008, REQ-075, REQ-015 · Sprint: 1 · Branch: `feat/AIAD-138-hourly-incremental`

## Areas likely touched
- `backend/src/aiad/sync/scheduler.py`, `sync/incremental.py`
- `backend/tests/sync/test_incremental.py`

## Acceptance checks
- Given a finished backfill, when 60 minutes pass, then an incremental job runs from the saved cursor (REQ-008).
- Given a failed incremental run, when the next run starts, then it starts from the last successful cursor and the sync status shows the failure.

## Dependencies
- AIAD-137

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-30 (orchestrator): From the AIAD-137 review: register sync.backfill (make_backfill_handler with a real open_connector) in worker REGISTRY together with the connector factories.
- 2026-11-30 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (orchestrator): From AIAD-136 review: when the TeamOS worker is wired, (1) incremental since must come from the last successful run, not a fixed window; (2) the excluded-pages loader must fail closed under RLS: zero rows without tenant context must stop the run.
- 2026-11-30 (backend-engineer): Sync-finish trigger deferred from AIAD-139: when a MOCO or Jira sync run finishes, enqueue the people.match job with a tenant-wide dedupe key (for example people.match:tenant). Until this is wired, matching does not run on its own; the outbox route people.match stays in place.
- 2026-11-30 (planner): MOCO scope (Management 2026-11-30), no state change: AIAD-266 adds MocoConnector(areas=...) with a safe default (users, absences, time entries) and load_areas(session, tenant_id) in connectors/moco/areas.py. When this task registers the MOCO factory, pass areas=await load_areas(...); whichever PR merges second wires it. No other overlap: AIAD-266 does not touch sync/scheduler.py or sync/incremental.py. The MOCO incremental cursor may resume on an off entity; AIAD-266 skips to the next on entity.
- 2026-11-30 (planner): Decision 2, option (b) (Tech Lead 2026-11-30), no state change: passing the since high-water mark of the last successful run to the MOCO, Jira and TeamOS connectors is AIAD-269 (risk:medium, sprint-1). Registering sync.backfill and sync.incremental in the worker REGISTRY with the per-source open_connector factories (MOCO load_areas, shared RequestBudget, TeamOS fail-closed excluded-pages loader, map_moco after write_raw, people.match trigger) is AIAD-270 (risk:high, sprint-1), which AIAD-269 blocks. AIAD-138 keeps its scope: scheduler, run_incremental and make_incremental_handler; the earlier wiring notes on this item move to AIAD-270.
