---
key: AIAD-372
type: task
title: Start the first import after business hours or now (OQ-51 a), with audit
status: done
parent: AIAD-357
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 321
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/280
---
## Goal
An Admin can start the first import of a source at once; every other backfill keeps the quiet-hours rule.

Brief: [docs/tasks/AIAD-372.md](../../tasks/AIAD-372.md) · Requirements: REQ-092, REQ-007, REQ-011, REQ-012, REQ-002 · Risk: risk:high · Estimate: S · Sprint: 2 (rank 321) · Branch: `feat/AIAD-372-first-import-start-now` · Approx. lines: 160 · Tokens: ≈0.6M

## Areas likely touched
- `backend/src/aiad/sync/backfill.py`
- `sync/queue.py`
- `backend/src/aiad/admin/audit.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given 10:00 Europe/Berlin and no `startNow`, then the job has `run_after` = 18:00 Europe/Berlin of that day (REQ-092).
- Given 10:00 and `startNow` on a first import, then one low-lane job with `run_after <= now` exists and one `connector.import_started_now` audit row exists (REQ-092, REQ-002).
- Given a waiting job and `startNow`, then 202, still one job, and its `run_after <= now` (REQ-092).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_first_import.py tests/sync/test_backfill.py`

## Dependencies
- AIAD-367

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08 (backend-engineer): ready -> in_progress
- 2026-12-08 (backend-engineer): in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
