---
key: AIAD-13
type: story
title: REQ-001 Define one connector contract for all sources
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
---
As an Admin, I want every source connector to follow one contract for configuration, backfill, incremental sync, reconciliation and status, so that I set up and monitor every source in the same way and new sources plug in without changes to the core.

## Acceptance criteria
- Given a connector that implements the contract, when an Admin enables it for a tenant, then the scheduler runs its backfill, incremental sync and reconciliation without connector-specific scheduler code.
- Given any connector run, when the run ends (success or failure), then AIAD writes a sync run log entry with tenant, source, job type, start time, end time, record counts and status.
- Given a connector loads data, when it writes to the `raw` schema, then it writes payloads only for entities that the data inventory (PRD section 6) marks as stored.

## Notes
- Requirement: REQ-001 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1.
- Used by REQ-003 to REQ-006 and by the Could connectors REQ-044 and REQ-045. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-001], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
