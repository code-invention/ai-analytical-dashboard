---
key: AIAD-352
type: task
title: Let an Admin review and confirm a stopped reconcile through the admin API
status: done
parent: AIAD-21
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 312
---
## Goal
An Admin sees the newest stopped reconcile of a source with the rows per entity that it would delete (`GET /api/admin/connectors/{source}/reconcile/stopped`), and confirms it (`POST /api/admin/connectors/{source}/reconcile/confirm` with `runId`). The API queues a `sync.reconcile` job with `confirmedRunId`, and the worker (AIAD-351) deletes up to the counts that the Admin saw. Tech Lead decision 2026-12-07 (main session).

Brief: [docs/tasks/AIAD-352.md](../../tasks/AIAD-352.md).

Requirements: REQ-009, REQ-010, REQ-058, REQ-095, REQ-002 · Risk: risk:high (Admin authorization path that releases a delete of personal data) · Estimate: M · Sprint: 2 (rank 312)

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `docs/api/openapi.yaml`, `docs/runbook.md`, `backend/tests/admin/test_reconcile_confirm.py` (new)

## Acceptance checks
- Given a stopped run as the newest reconcile run, when an Admin confirms it, then the API answers 202 and queues one `sync.reconcile` job with `confirmedRunId` and the dedupe key `reconcile:<source>`.
- Given an older stopped run, a run of another source or tenant, or an open reconcile job, then the API answers 409 or 404 and queues nothing.
- Given a Management user, then both endpoints answer 403.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_reconcile_confirm.py tests/admin/test_sync_trigger.py tests/sync/test_reconcile.py`

## Dependencies
- AIAD-351
- AIAD-367

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created as the second part of the reconcile mass-delete guard (Tech Lead decision 2026-12-07, main session, relayed by the Orchestrator). risk:high. Rank 312.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: Q4 (a): the Manage panel gets "Confirm the cleanup" (AIAD-382), and REQ-095 has the criterion. This task writes the audit row connector.cleanup_confirmed; it now depends on AIAD-367 (rank 311.5).
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/278
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
