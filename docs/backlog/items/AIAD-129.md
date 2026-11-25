---
key: AIAD-129
type: task
title: Add the transactional outbox and the dispatcher
status: done
parent: AIAD-13
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1260
---
## Goal
`publish(event)` writes the PRD Appendix A.1 envelope to `app.outbox_event` in the same transaction as the data change; the dispatcher turns events into jobs (index update, aggregate refresh, link suggestions); duplicate `event_id`s are harmless.

Brief: [docs/tasks/AIAD-129.md](../../tasks/AIAD-129.md) · Requirements: REQ-001, REQ-016, REQ-021 · Sprint: 1 · Branch: `feat/AIAD-129-outbox-dispatcher`

## Areas likely touched
- `backend/src/aiad/sync/outbox.py`
- `backend/migrations/versions/0007_outbox.py`
- `backend/tests/sync/test_outbox.py`

## Acceptance checks
- Given a rolled-back data change, when the dispatcher runs, then no event and no job exist.
- Given the same event twice, when dispatched, then one job exists.

## Dependencies
- AIAD-128

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-25 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-25 (backend-engineer): ready -> in_progress
- 2026-11-25 (orchestrator): Follow-up (PR review finding 3): no retention for app.outbox_event. Dispatched rows stay; no role has DELETE. A later task needs a retention migration (DELETE grant plus a policy on dispatched_at older than an interval) and a purge job.
- 2026-11-25 (orchestrator): Follow-up (PR review finding 4): each outbox event makes one aggregate.refresh job on the high lane, so a backfill can flood that lane (PRD A.2). The aggregate-refresh handler task decides lane and coalescing. Throughput cap: 100 events per tenant per 10 s tick.
- 2026-11-25 (orchestrator): in_progress -> done
