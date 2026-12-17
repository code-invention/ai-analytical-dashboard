---
key: AIAD-496
type: task
title: "Asana connector: backfill and incremental sync of projects and tasks"
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/432
---
## Goal
The Asana connector imports the selected projects and their tasks into `raw.record` and keeps them current: a first import of 24 months with resume, and an hourly sync of the changes.

Brief: [docs/tasks/AIAD-496.md](../../tasks/AIAD-496.md) · Requirements: REQ-098, REQ-007, REQ-008, REQ-011 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-496-asana-backfill-incremental` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/connectors/asana/connector.py`, `backend/src/aiad/connectors/asana/mapping.py`, `backend/tests/connectors/asana/`.

## Acceptance checks
- Given two selected projects with more than 100 tasks each, when the backfill runs, then each open task and each task completed in the last 24 months is in `raw.record`, and a task completed before the window is not (REQ-098, REQ-007).
- Given a backfill that stops in the middle of a project, when it runs again, then it continues from the stored cursor and creates no second record of a task (REQ-007).
- Given a stored offset token that Asana refuses, when the backfill continues, then it reads that project again from its first page, ends with success and creates no second record (REQ-007).
- Given a task in two selected projects and in one project that is not selected, when AIAD stores it, then there is one record with the two selected projects and their section names (REQ-098).
- Given a task that changed or that a user completed after the last run, when the incremental sync runs, then the record has the new values (REQ-008).
- Given a selected project that a user renamed or archived after the last run, when the incremental sync runs, then the project record has the new values, and the run sends one project request for each selected project (REQ-098, REQ-008).
- Given a project that the config does not list, then the connector sends no request for it (REQ-098).
- Given a 429 from Asana, then the connector waits `Retry-After` and continues inside the budget (REQ-011).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana`

## Dependencies
- AIAD-495

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-495, 496, 497 and 498 (one commit for each task, PR 432), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): Review of PR 432 (findings 2 and 3): only a 404 counts as a deleted project. A 403 fails the sync run and the reconcile, so a pause in the access purges nothing. A run fails when Asana returns none of the selected projects, and it logs the count of skipped projects.
