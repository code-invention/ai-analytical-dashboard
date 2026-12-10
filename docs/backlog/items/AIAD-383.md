---
key: AIAD-383
type: task
title: Count a confirmed Jira deselect in "Change what to sync" as the reconcile
  guard confirmation (deselected projects only)
status: done
parent: AIAD-21
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 2902.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/348
---
## Goal
When an Admin deselects Jira projects in "Change what to sync" and confirms the removal warning, the reconcile that follows deletes the issues and sprints of those projects without a guard stop. Every other entity stays guarded.

Brief: [docs/tasks/AIAD-383.md](../../tasks/AIAD-383.md) · Requirements: REQ-009, REQ-010, REQ-091, REQ-095 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 2902.5) · Branch: `feat/AIAD-383-reconcile-guard-deselect-confirm` · Approx. lines: 260 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/sync/reconcile.py`
- `backend/src/aiad/admin/audit.py`

## Acceptance checks
- Given a confirmed deselect of a project that holds 40% of the issues, then the reconcile deletes its issues and ends `success` (REQ-009, REQ-010).
- Given the same deselect without `confirmRemoval`, then the guard stops the run as before (REQ-009).
- Given a confirmed deselect and a listing that also misses 30% of the issues of a selected project, then the guard stops the run (REQ-009).
- End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py tests/admin/test_connector_config.py && cd ../frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-351
- AIAD-352
- AIAD-382

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
