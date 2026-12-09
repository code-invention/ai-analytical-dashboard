---
key: AIAD-382
type: task
title: "Build the Manage panel of a data source: runs, last error and the actions"
status: done
parent: AIAD-360
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 2902
---
## Goal
"Manage" on a "Connected" or "Sync failed" card shows the status, the last successful sync, the recent runs, the last error and the actions "Test again", "Replace access", "Change what to sync", "Pause sync" or "Resume sync", and "Remove access".

Brief: [docs/tasks/AIAD-382.md](../../tasks/AIAD-382.md) · Requirements: REQ-095, REQ-058, REQ-091, REQ-009, REQ-076 · Risk: risk:high (raised in review, PR #331) · Estimate: M · Sprint: 3 (rank 2902) · Branch: `feat/AIAD-382-manage-panel` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- `frontend/src/features/data-sources/ManagePanel.tsx` (new), `manage.ts` (new), `manage-strings.ts` (new), `manage-panel.test.tsx` (new)
- `frontend/src/features/data-sources/DataSources.tsx`, `SourceCard.tsx`, `strings.ts`, `ConnectDialog.tsx`
- `frontend/src/features/data-sources/JiraChoice.tsx`, `sync-import.test.tsx`, `data-sources.test.tsx`
- `frontend/e2e/a11y.spec.ts`, `frontend/e2e/screens/aiad-382.spec.ts` (new)

## Acceptance checks
- Given a connected source, then "Manage" shows the runs and the last error (REQ-095, REQ-058).
- Given "Replace access" with a failing key, then the old access stays and the message shows (REQ-095).
- Given "Pause sync", then the card says "Sync paused" and stays "Connected" (REQ-095).
- Given "Change what to sync" for Jira and a saved project that the list no longer returns, then the Admin can remove it behind the removal warning; without that choice the save keeps it (REQ-091). Source: main-session review of PR #315 (AIAD-374).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-381
- AIAD-374
- AIAD-201
- AIAD-352

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (planner): acceptance check and brief extended: the Jira step of Change what to sync lets the Admin remove a saved project that the list no longer returns (main-session review of PR #315)
- 2026-12-09 (planner): Areas likely touched and the brief file list added from the code on development (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): 2026-12-09 Orchestrator: one PR over 400 lines accepted (Manage, cleanup and Jira removal belong together)
- 2026-12-09 (orchestrator): 2026-12-09 Orchestrator: merged after APPROVE on a64e1282; non-blocking findings 1-6 of the last review (stale error in the warning, Escape in a confirm step, footer Close after refetch, Close while busy, sync-runs refresh, unused testing string) and the board-crop column go to a planner follow-up
- 2026-12-09 (orchestrator): in_review -> done
