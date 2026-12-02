---
key: AIAD-166
type: task
title: Add live lookup tools for Jira and TeamOS and drop results from saved state
status: done
parent: AIAD-51
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2160
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/167
---
## Goal
`live_lookup_jira` (comments, attachments list, history, linked issues) and `live_lookup_teamos` (latest page text) call the connector `live_lookup()` with the tenant's read-only credentials; TAL and excluded pages return nothing; results are wrapped as data blocks and removed from the saved checkpoint state after the turn (answer text stays).

Brief: [docs/tasks/AIAD-166.md](../../tasks/AIAD-166.md) · Requirements: REQ-039, REQ-040, REQ-069 · Sprint: 2 · Branch: `feat/AIAD-166-live-lookup-jira-teamos`

## Areas likely touched
- `backend/src/aiad/agent/tools/live_lookup.py`, connector `live_lookup()` in `connectors/jira` and `connectors/teamos`
- `backend/tests/agent/tools/test_live_lookup.py`

## Acceptance checks
- Given a TAL issue key or an excluded page, when looked up, then the tool returns nothing (REQ-039).
- Given a finished turn, when the checkpoint is read, then no lookup result is in it and nothing was written to `raw`, `core` or `curated`.

## Dependencies
- AIAD-161
- AIAD-134
- AIAD-136

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (backend-engineer): Tech Lead accepted the PR size overrun (about +800 lines against the 400 target) on 2026-12-02; no split. Live lookup rule recorded in docs/tasks/AIAD-166.md.
- 2026-12-02 (orchestrator): in_review -> done
