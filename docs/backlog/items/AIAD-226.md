---
key: AIAD-226
type: task
title: Index Jira issue summaries and descriptions for selected projects, never
  TAL (Could)
status: ready
parent: AIAD-35
labels:
  - backend
  - risk:high
estimate: S
rank: 3360
---
## Goal
The index pipeline adds Jira issue summaries and descriptions of selected projects with client, project, source and date tags; TAL is never indexed; comments stay live-only (OQ-08).

Brief: [docs/tasks/AIAD-226.md](../../tasks/AIAD-226.md) · Requirements: REQ-023, REQ-004 · Sprint: none (left sprint 3 on 2026-12-09, Tech Lead) · Branch: `feat/AIAD-226-jira-text-index`

## Areas likely touched
- `backend/src/aiad/knowledge/index_job.py` (Jira source)
- `backend/tests/knowledge/test_jira_index.py`

## Acceptance checks
- Given selected projects, when the index runs, then their issue text is searchable with tags (REQ-023).
- Given TAL, when the index runs, then nothing from it is indexed.

## Dependencies
- AIAD-276
- AIAD-145
- AIAD-134

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (planner): added dependency AIAD-276 (follow-up from the AIAD-270 reviews)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: Code Invention does not use Jira, and the need of the other tenants is not known yet. The item leaves sprint 3 (label removed) and stays in the backlog (Could).
- 2026-12-09 (orchestrator): ready -> backlog
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
