---
key: AIAD-20
type: story
title: REQ-008 Poll sources hourly for incremental updates
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
---
As a Management user, I want AIAD to fetch source changes every hour, so that dashboards and answers show data that is at most one hour old.

## Acceptance criteria
- Given a source with a finished backfill, when one hour has passed since the last incremental sync, then AIAD fetches the changes since the last saved cursor.
- Given a record that changed in the source, when the next incremental sync ends, then AIAD shows the changed values (freshness target REQ-075).
- Given an incremental sync that fails, when the next run starts, then it continues from the last successful cursor and the sync status shows the failure.

## Notes
- Requirement: REQ-008 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.

## Definition of done
Tests tagged [REQ-008], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
