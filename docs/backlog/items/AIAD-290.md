---
key: AIAD-290
type: task
title: Backfill the history of a Jira project that is added to the selection later
status: backlog
parent: AIAD-22
labels:
  - backend
  - risk:medium
---
## Goal
When an Admin adds a Jira project to the connector selection (`projects` in the Jira connector config, REQ-010) after the first backfill, AIAD fetches that project's history (REQ-007: 24 months). Today the incremental run reads only changes since the high-water mark (AIAD-269), so the older issues, sprints and status changes of a newly selected project are never synced. Proposed: on a config change that adds a project, queue a backfill limited to the added projects, with its own cursor, so the running incremental of the other projects is not reset. Jira is optional and not used now (Tech Lead 2026-11-26). From the PR #152 review follow-ups. No brief yet.

## Areas likely touched
- `backend/src/aiad/connectors/jira/connector.py`, `backend/src/aiad/sync/backfill.py`, the connector config API (AIAD-155)
- `backend/tests/connectors/jira/`, `backend/tests/sync/`

## Acceptance checks
- Given a Jira connector with project A backfilled, when an Admin adds project B, then a backfill job for B runs and B's issues older than the high-water mark are in `raw` (REQ-010, REQ-007).
- Given project TAL added to the selection, when the config is saved, then no backfill runs for it (REQ-004).

## Dependencies
- AIAD-155

## Log
- 2026-12-02 (planner): created
