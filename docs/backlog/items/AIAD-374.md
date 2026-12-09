---
key: AIAD-374
type: task
title: Add the "Choose what to sync" and "First import" steps to the connect dialog
status: done
parent: AIAD-356
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: M
rank: 323
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/315
---
## Goal
After a passed test, the Admin chooses what to sync from lists (step 3) and starts or schedules the first import (step 4). A source with access but no first import offers "Continue setup".

Brief: [docs/tasks/AIAD-374.md](../../tasks/AIAD-374.md) · Requirements: REQ-091, REQ-092, REQ-010, REQ-086, REQ-076 · Risk: risk:medium · Estimate: M · Sprint: 2 (rank 323) · Branch: `feat/AIAD-374-connect-dialog-sync-import` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- `docs/api/openapi.yaml`

## Acceptance checks
- Given 12 TeamOS databases, then the search filters by title; given none, then the help and "Refresh" show (REQ-091).
- Given a pasted page link, then the API message shows and nothing is saved (REQ-091).
- Given the Jira list, then TAL cannot be selected and "Next" needs one project (REQ-091, REQ-010).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-373
- AIAD-371
- AIAD-372

## Log
- 2026-12-07 (planner): created
- 2026-12-08: backlog -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: PR size over 400 lines accepted as one PR by the Orchestrator on 2026-12-08. Source: the Tech Lead's standing instruction of 2026-12-08 to the Orchestrator session (finish sprint 2 today, decide without waiting for approval). This is not a Tech Lead approval of this PR. The Orchestrator reports it in the sprint status.
- 2026-12-09: in_review -> done
