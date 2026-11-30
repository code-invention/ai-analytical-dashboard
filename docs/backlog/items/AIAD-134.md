---
key: AIAD-134
type: task
title: Sync Jira issues, sprints and status changes for selected projects, never TAL
status: done
parent: AIAD-16
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1310
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/111
---
## Goal
The Jira connector syncs issues (key, type, status, priority, assignee, dates, sprint, epic), sprints, status-change timestamps and user IDs for the projects selected in `app.connector`, with TAL excluded in code.

Brief: [docs/tasks/AIAD-134.md](../../tasks/AIAD-134.md) · Requirements: REQ-004, REQ-010, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-134-jira-connector`

## Areas likely touched
- `backend/src/aiad/connectors/jira/connector.py`, `jira/mapping.py`
- `backend/tests/connectors/jira/test_jira.py`, fixtures (synthetic)

## Acceptance checks
- Given TAL in the selection, when the sync runs, then no TAL data is stored (REQ-004).
- Given payloads with worklogs and comments, when the sync runs, then neither is stored.
- Given two selected projects, when the sync runs, then only their issues are stored (REQ-010).

## Dependencies
- AIAD-130
- AIAD-118

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-26 (orchestrator): Tech Lead 2026-11-26: AIAD-102 removed from the dependencies; code and tests use synthetic fixtures. The first real sync on Dev needs AIAD-102.
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26 (backend-engineer): ready -> in_progress
- 2026-11-26 (orchestrator): in_progress -> in_review
- 2026-11-26 (orchestrator): Tech Lead decision 2026-11-26: the PR size is accepted.
- 2026-11-26 (orchestrator): Tech Lead decision 2026-11-26: the fixed `updated >= -2h` incremental window is accepted for now. A contract change (the sync core passes the last successful incremental run time to `incremental()`) follows as a separate item in the next sprint. Until then, run a backfill after a worker outage longer than 2 hours.
- 2026-11-26 (orchestrator): Tech Lead decision 2026-11-26: the narrow TAL sprint fix (drop sprints whose origin board is in TAL) is accepted now. The full fix (store only sprints referenced by in-scope issues) becomes a sprint-2 follow-up item, and that item blocks the task that wires the Jira connector into a real sync run, so no real Jira sync runs before it lands.
- 2026-11-26 (orchestrator): in_review -> done
- 2026-11-26 (orchestrator): Round-3 review (APPROVE) left two non-blocking findings for follow-up items: (1) status transitions from an issue's TAL period are stored for issues moved out of TAL (REQ-004/REQ-077; the Tech Lead decides severity); (2) any HTTP 400 from /board/{id}/sprint is read as no sprints; skip kanban boards by type and raise on other 400s.
