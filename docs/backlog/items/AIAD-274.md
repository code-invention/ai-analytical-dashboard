---
key: AIAD-274
type: task
title: Map Jira and TeamOS records from raw into core after each sync page
status: done
parent: AIAD-20
labels:
  - backend
  - risk:high
  - sprint-2
estimate: L
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/138
---
## Goal
Gap found in AIAD-270: only MOCO pages are mapped from `raw` into `core` (`sync/hooks.py`). No backlog item maps Jira issues, sprints and status changes or TeamOS project and client pages into `core`, so these records stay in `raw`. Planner: check the plan and the curated views that need them, write the brief and set the sprint.

## Areas likely touched
- `backend/src/aiad/sync/hooks.py`, `backend/src/aiad/core/` mappers
- `backend/tests/sync/`

## Acceptance checks
- Given a Jira or TeamOS sync page, when it is written to `raw`, then the mapped rows are in `core` in the same transaction.

## Dependencies
- AIAD-270

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
- 2026-12-01 (orchestrator): Part A merged in PR #138 closes this item; Part B (Jira) moved to AIAD-281.
