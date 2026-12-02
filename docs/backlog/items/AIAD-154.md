---
key: AIAD-154
type: task
title: Reconcile deleted, deselected and excluded records nightly across raw,
  core, aggregates and index
status: done
parent: AIAD-21
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2040
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/154
---
## Goal
At `RECONCILE_CRON` (02:00 Europe/Berlin) each connector's `reconcile()` lists source IDs; the core deletes missing records, deselected Jira projects and excluded TeamOS pages from `raw`, `core`, the curated aggregates and `core.document_chunk`, and logs counts in `app.sync_run`.

Brief: [docs/tasks/AIAD-154.md](../../tasks/AIAD-154.md) · Requirements: REQ-009, REQ-075, REQ-057, REQ-010 · Sprint: 2 · Branch: `feat/AIAD-154-nightly-reconciliation`

## Areas likely touched
- `backend/src/aiad/sync/reconcile.py`, connector `reconcile()` methods
- `backend/tests/sync/test_reconcile.py`

## Acceptance checks
- Given a record deleted in the source, when reconciliation runs, then it is gone from `raw`, `core`, aggregates and the index (REQ-009).
- Given a deselected Jira project or an excluded page, when reconciliation runs, then all its stored and indexed data is gone (REQ-010, REQ-057).
- Given a MOCO area that is off, when reconciliation runs, then the earlier records of that area stay (OQ-47b, decided, Tech Lead 2026-11-30).

## Dependencies
- AIAD-274
- AIAD-138
- AIAD-270
- AIAD-145
- AIAD-134
- AIAD-136

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-154.md.
- 2026-11-30 (planner): Dependency AIAD-270 added: the sync.reconcile handler uses its open_connector factory. OQ-47b decided (Tech Lead 2026-11-30): off MOCO areas keep their earlier records; AIAD-269 purge task deleted (key reused for the since task).
- 2026-12-01 (orchestrator): added dependency AIAD-274 (follow-up from the AIAD-270 reviews)
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): Note from AIAD-276: when a page is un-excluded after reconcile deleted it, the code must call `enqueue_reindex`. The outbox `event_id` is `uuid5(tenant:page:last_edited_at)`, and `ON CONFLICT DO NOTHING` drops the event of a recreated row (see `backend/src/aiad/connectors/teamos/core_mapping.py:172`).
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (backend-engineer): in_review -> done
