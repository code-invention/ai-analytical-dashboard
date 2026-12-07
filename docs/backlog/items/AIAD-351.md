---
key: AIAD-351
type: task
title: Stop a reconcile that would delete more than a set share of a source's
  rows (mass-delete guard in the worker)
status: done
parent: AIAD-21
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 311
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/270
---
## Goal
A reconcile that would delete more than `RECONCILE_MAX_DELETE_PERCENT` (default 20) of the stored rows of any entity of a source stops before it deletes them. It writes a failed `app.sync_run` row with `error = 'MassDeleteStopped'` and the counts per entity. Excluded TeamOS pages are still purged (decided, Tech Lead 2026-12-07 via main session: Q2 a). An entity with fewer than 5 rows to delete does not trip the guard, unless all of its rows would go (Q1 b). A reconcile job that carries a confirmed run ID (AIAD-352) deletes up to the counts of that run. Tech Lead decision 2026-12-07 (main session). The check per entity covers the TeamOS case with a wrong, empty or other database ID: the listing then returns all documents but no project and no client.

Brief: [docs/tasks/AIAD-351.md](../../tasks/AIAD-351.md).

Requirements: REQ-009, REQ-010, REQ-057, REQ-058, REQ-077 · Risk: risk:high (deletes personal data; worker setting) · Estimate: M · Sprint: 2 (rank 311)

## Areas likely touched
- `backend/src/aiad/sync/reconcile.py`, `backend/src/aiad/config.py`, `backend/src/aiad/worker.py`, `deploy/compose.yaml`, `deploy/.env.example`, `docs/architecture.md` §12, `docs/runbook.md`, `backend/tests/sync/test_reconcile.py`, `backend/tests/sync/test_build_registry.py`, `backend/tests/test_config.py`, `backend/tests/test_compose_reconcile_env.py` (new), `backend/src/aiad/sync/runs.py` and `backend/tests/sync/test_runs.py` (`RunCounts.run_id`)
- Q1 to Q3 decided (Tech Lead 2026-12-07 via main session: Q1 b, Q2 a, Q3 b). Q3 (the confirmed Jira deselect) is split out to AIAD-383.
- New setting (not a secret): `RECONCILE_MAX_DELETE_PERCENT`, integer 1 to 100, default 20. In `deploy/compose.yaml` it is `${RECONCILE_MAX_DELETE_PERCENT:-20}`, because the `.env` files on the VM do not have it yet and an empty value stops the worker.

## Acceptance checks
- Given a listing that misses 30% of the stored rows of an entity, when the reconcile runs, then nothing is deleted, the run is `failed` with `MassDeleteStopped` and counts, and the job is not retried.
- Given a TeamOS listing with documents but no project and no client, then nothing is deleted and the run stops.
- Given an excluded page and a listing that trips the guard, then the excluded page is still purged.
- End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py tests/sync/test_build_registry.py tests/sync/test_runs.py tests/test_config.py tests/test_compose_reconcile_env.py`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the Tech Lead decision of 2026-12-07 (main session, relayed by the Orchestrator). The work is over 400 lines, so it is split: this item (worker guard) and AIAD-352 (admin confirm API). The guard checks each entity, because a check on the source total misses the TeamOS wrong-database case. risk:high. Rank 311.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07 (planner): Review of PR #263 (head cf115fc): compose uses ${RECONCILE_MAX_DELETE_PERCENT:-20}, because the .env files on the VM do not have the name yet and an empty value stops the worker. A compose test checks the default. Goal says 'any entity of a source'.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: the check runs per entity type, confirmed. The other three guard questions (minimum row count, purge of excluded pages when the guard stops a run, a Jira deselect that stops until an Admin confirms) are open; the brief marks each one 'Proposal, awaiting Tech Lead approval' with a recommendation: (b) minimum of 5 rows unless all rows go, (a) purge excluded pages anyway (REQ-057), (b) the deselect dialog confirms the deselected projects only.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: the guard checks each entity type (confirmed). Q1 (b): ignore an entity when fewer than 5 rows would go, unless all would go. Q2 (a): purge excluded TeamOS pages also when the guard stops. Q3 (b): the confirmed deselect in the dialog counts as the confirmation for the deselected projects only; split out to AIAD-383 because the dialog does not exist yet. Brief and item updated, including the PR #263 review notes (Q2 wording, .env.example fallback).
- 2026-12-07: ready -> in_progress
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (orchestrator): Orchestrator accepts PR size overrun (~565 lines, mostly tests); no split
- 2026-12-07 (orchestrator): in_review -> done
