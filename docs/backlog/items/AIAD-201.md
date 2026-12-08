---
key: AIAD-201
type: task
title: "Add the Data sources overview API: status, last successful sync, record
  counts, first-import state and run history"
status: done
parent: AIAD-365
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 316
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/283
---
## Goal
`GET /api/admin/connectors` returns per source the card data of REQ-088: status, paused flag, last successful sync, last run, record counts per entity type and the first-import state. `GET /api/admin/sync-runs?source=&limit=` lists the recent runs (REQ-058).

Brief: [docs/tasks/AIAD-201.md](../../tasks/AIAD-201.md) · Requirements: REQ-088, REQ-058, REQ-007, REQ-013, REQ-053 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 316) · Branch: `feat/AIAD-201-sync-overview-api` · Approx. lines: 380 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/model/sync.py`
- `backend/src/aiad/sync/queue.py`
- `backend/src/aiad/admin/access_messages.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given no stored access, then `status = not_connected`; given a failed last reconcile after a successful incremental, then `sync_failed` with a message; given only successful runs, then `connected` (REQ-088).
- Given 3 time entries and 2 people in `raw.record` of tenant A and rows of tenant B, then the counts of tenant A are `{time_entry: 3, person: 2}` and hold nothing of tenant B (REQ-088, REQ-053).
- Given a waiting backfill job, then `firstImport.state = scheduled` with `runAfter`; a locked job gives `running`; a successful backfill run gives `succeeded` with its counts (REQ-088).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_sync_overview.py`

## Dependencies
- AIAD-138
- AIAD-368

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): added dependency AIAD-275 (follow-up from the AIAD-270 reviews)
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: pulled into sprint 2 (rank 316). Re-planned by the planner as the Data sources overview API (REQ-088, REQ-058); risk raised to risk:high (SECURITY DEFINER counts function); dependency AIAD-275 dropped (no request budget on the cards).
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/283
- 2026-12-08 (orchestrator): in_review -> done
