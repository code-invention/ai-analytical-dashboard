---
key: AIAD-499
type: task
title: Asana workspace and project choice for step 3 of the connect dialog
status: done
parent: AIAD-488
labels:
  - frontend
  - risk:medium
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/434
---
## Goal
Step 3 of the connect dialog has an Asana choice: it shows the workspace, lists the projects of the workspace, and saves the selection. The step is not reachable from the page until AIAD-500 adds the Asana card.

Brief: [docs/tasks/AIAD-499.md](../../tasks/AIAD-499.md) · Requirements: REQ-098, REQ-091, REQ-076 · Risk: risk:medium · Estimate: M · Branch: `feat/AIAD-499-asana-project-choice` · Approx. lines: 350

## Areas likely touched
- `frontend/src/features/data-sources/` (`AsanaChoice.tsx` new or a shared choice component, `SyncStep.tsx`, `sync.ts`, `sync-strings.ts`, `api.ts`, a new test file).

## Acceptance checks
- Given an account with one workspace, when step 3 opens, then it shows the name of the workspace and the project list (REQ-098).
- Given an account with two workspaces, when step 3 opens, then the Admin selects a workspace first, and the list shows the projects of that workspace (REQ-098).
- Given more than 10 projects, then a search field filters the list by name, and "Select all" selects the projects that the list shows (REQ-091).
- Given no selected project, when the Admin selects "Next", then the step shows a message and stays (REQ-098).
- Given a saved selection that the Admin changes so that a project goes, then the confirm step shows before the save (REQ-091).
- Given a keyboard user, then each control is reachable, the list has a name for a screen reader, and the focus moves to the heading of the step (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-497

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
