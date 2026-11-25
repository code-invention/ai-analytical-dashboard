---
key: AIAD-128
type: task
title: Build the Postgres job queue with fair lanes, the worker loop and the
  APScheduler enqueuer
status: done
parent: AIAD-24
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1250
---
## Goal
`app.job` (tenant, lane `high|low`, kind, payload, dedupe key, run_after, attempts, lease) with dequeue by `FOR UPDATE SKIP LOCKED`: high lane first, then the tenant with the oldest `last_served_at`; `WORKER_CONCURRENCY` slots with one slot high-lane only; exponential retries; APScheduler only enqueues.

Brief: [docs/tasks/AIAD-128.md](../../tasks/AIAD-128.md) · Requirements: REQ-012, REQ-008, REQ-001 · Sprint: 1 · Branch: `feat/AIAD-128-job-queue-worker-scheduler`

## Areas likely touched
- `backend/src/aiad/sync/queue.py`, `sync/worker.py`, `sync/scheduler.py`
- `backend/migrations/versions/0006_job_queue.py`
- `backend/tests/sync/test_queue.py`

## Acceptance checks
- Given a queued backfill and a queued incremental job, when a worker is free, then it takes the incremental first (REQ-012).
- Given same-lane jobs of tenants A and B, when workers take jobs, then they alternate A, B, A, B.
- Given a backfill that fills the low lane, when an incremental job is queued, then the high-only slot runs it within one poll interval.
- Given `pg_policies` on `app.job`, when listed, then no policy uses `FOR ALL`.

## Dependencies
- AIAD-127

## Log
- 2026-11-10 (planner): created
- 2026-11-12 (orchestrator): From the PR #17 review: deploy/compose.yaml runs the worker as python -m aiad.worker. This task plans aiad.sync.worker. Either provide an aiad.worker entry point or change the compose command in this PR, so the worker does not crash-loop on Dev.
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (orchestrator): 2026-11-24 Tech Lead: split into PR-A (migration, queue, isolation; risk:high) and PR-B (worker, scheduler, apscheduler; risk:medium), as the reviewer proposed. PR-B depends on PR-A.
- 2026-11-25 (orchestrator): ready -> in_progress
- 2026-11-25 (orchestrator): PR-A migration renumbered to 0010 (down_revision 0009, after AIAD-130). AIAD-131 takes 0011 after PR-A.
- 2026-11-25 (orchestrator): PR-A covers queue, migration and isolation. Still open for PR-B: python -m aiad.worker and compose, high-only slot check, WORKER_CONCURRENCY and the APScheduler enqueuer. PR-B must use the new renew/complete/fail bool results. AIAD-128 stays in_progress until PR-B merges.
- 2026-11-25 (backend-engineer): 2026-11-25 Tech Lead: the scheduler enqueues for every tenant with an enabled connector and does not filter on status = 'live' (REQ-085).
- 2026-11-25 (orchestrator): in_progress -> done
