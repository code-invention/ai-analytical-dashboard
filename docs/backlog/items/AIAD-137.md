---
key: AIAD-137
type: task
title: Run 24-month backfills on the low lane with checkpoint resume and the
  manual sync trigger
status: done
parent: AIAD-19
labels:
  - backend
  - risk:medium
  - sprint-1
estimate: M
rank: 1340
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/115
---
## Goal
Enabling a connector or `POST /api/admin/connectors/{source}/sync` queues a 24-month backfill on the low lane; it checkpoints after each page in `app.sync_cursor`, resumes after restart without duplicates, prefers `BACKFILL_QUIET_HOURS`, and records counts per entity in `app.sync_run`.

Brief: [docs/tasks/AIAD-137.md](../../tasks/AIAD-137.md) · Requirements: REQ-007, REQ-012, REQ-011 · Sprint: 1 · Branch: `feat/AIAD-137-backfill-resume`

## Areas likely touched
- `backend/src/aiad/sync/backfill.py`, `backend/src/aiad/admin/connectors.py` (trigger route)
- `backend/tests/sync/test_backfill.py`

## Acceptance checks
- Given a backfill killed after page 3, when the worker restarts, then it resumes at page 4 and the row counts equal a clean run (REQ-007).
- Given a finished backfill, when the run row is read, then status is complete with counts per entity.

## Dependencies
- AIAD-128
- AIAD-132

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-27 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30: ready -> in_progress
- 2026-11-30 (orchestrator): in_progress -> in_review
- 2026-11-30 (orchestrator): Follow-up (review): (1) validate BACKFILL_QUIET_HOURS with parse_quiet_hours in a Settings field_validator, so a bad value stops startup instead of a 500 per trigger. (2) sync.backfill is not in worker REGISTRY: the task that adds the connector factories (worker wiring, AIAD-138) registers make_backfill_handler. (4) The outer job session stays idle during a long backfill; let a handler skip the job session if idle_in_transaction_session_timeout is ever set.
- 2026-11-30 (orchestrator): in_review -> done
- 2026-11-30 (planner): Follow-up planned: registering sync.backfill with a real open_connector is AIAD-270 (not AIAD-138).
