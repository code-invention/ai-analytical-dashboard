---
key: AIAD-514
type: task
title: "Asana: remove the ID and the section name of a deselected project from
  the tasks that stay"
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/437
---
## Goal
When an Admin deselects an Asana project, a task that is also in another selected project stays. Its stored payload still holds the ID of the deselected project and the section name of that project. The purge removes both, so no data of a deselected project stays in `raw` (REQ-098, REQ-077). Found by the second review of PR 432 (non-blocking finding 1).

## Areas likely touched
- `backend/src/aiad/connectors/asana/` (the purge of a deselected project), `backend/tests/connectors/asana/`.

## Acceptance checks
- Given a task in two selected projects, when the Admin deselects one of them and the reconcile runs, then the stored payload of the task holds no ID and no section name of the deselected project (REQ-098).
- Given a task that is only in the deselected project, then it goes as today (REQ-009).
- The test needs the database and uses synthetic data only (ADR-008).

## Dependencies
- AIAD-497 (done).

## Log
- 2026-12-17 (orchestrator): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
