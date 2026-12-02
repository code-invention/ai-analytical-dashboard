---
key: AIAD-281
type: task
title: Map Jira records from raw into core after each sync page (AIAD-274 Part B)
status: done
parent: AIAD-20
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/161
---
## Goal
Part B of AIAD-274: map Jira sprints, issues and issue status changes from `raw.record` into `core` after each sync page, through a `jira` entry in `HOOKS`. Part A (TeamOS) merged as PR #138 and closed AIAD-274. Jira is optional and not used now (Tech Lead 2026-11-26).

Brief: [docs/tasks/AIAD-281.md](../../tasks/AIAD-281.md) (restates the Part B section of [AIAD-274](../../tasks/AIAD-274.md)) · Requirements: REQ-016, REQ-004, REQ-075, REQ-077 · Sprint: 2 · Branch: `feat/AIAD-281-jira-raw-to-core`

## Areas likely touched
- `backend/src/aiad/connectors/jira/core_mapping.py` (new), `backend/src/aiad/sync/hooks.py`
- `backend/tests/connectors/jira/test_core_mapping.py` (new)

## Acceptance checks
- The Part B checks in the AIAD-274 brief. Apply the PR #138 review lessons: run-end links select only rows whose target exists; de-duplicate by source_id per page; tolerate malformed timestamps.

## Dependencies
- AIAD-274

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-02 (backend-engineer): queue aggregate.refresh after Jira sync runs (PR #148 review)
- 2026-12-02 (planner): brief written (docs/tasks/AIAD-281.md)
- 2026-12-02 (backend-engineer): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
