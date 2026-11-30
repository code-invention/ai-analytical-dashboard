---
key: AIAD-264
type: story
title: REQ-086 Configure the MOCO areas to sync per tenant
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want AIAD to sync only the MOCO areas that are switched on for my tenant, so that AIAD stores no MOCO data outside the agreed scope and the scope can widen later without new code.

## Acceptance criteria
- Given the per-tenant MOCO area config, when someone reads it, then it lists every MOCO area that has connector code, each with the state "on" or "off".
- Given a tenant without its own config, when the MOCO connector runs, then only users, absences and time entries are on, and every other area is off.
- Given an area that is off for a tenant, when the MOCO backfill, incremental sync or reconciliation of that tenant runs, then AIAD sends no request for that area and stores no new record of it in `raw`, `core` or `curated`.
- Given time entries on and projects and tasks off, when the MOCO sync stores a time entry, then the time entry keeps the project and task ID and name from the time entry payload, and AIAD stores no other project or task data.
- Given a config change for tenant A, when the next MOCO run of tenant A starts, then the run uses the new config, and the config and data of every other tenant do not change.
- Given an area that is off, when the test suite runs, then the code and the tests of that area stay in the code base and pass.
- Given an area that was on and is now off, when the next sync and the nightly reconciliation run, then AIAD stops reading that area, deletes nothing, and the reconciliation does not touch the records of that area that AIAD stored earlier (decided, Tech Lead 2026-11-30, OQ-47b: the project needs all MOCO data later).

## Notes
- Requirement: REQ-086 in docs/requirements.md (user story). Added 2026-11-30 (Management decision on the MOCO scope, input through the Tech Lead).
- Priority: Must. PRD reference: 4.1, 6.
- Tasks: AIAD-266 (restriction and config), AIAD-267 (CLI). No purge task: switching an area off deletes nothing (Tech Lead 2026-11-30, OQ-47b; the purge task is deleted).

## Definition of done
Tests tagged [REQ-086], docs, reviewed, deployed to Dev.

## Log
- 2026-11-30 (planner): created
- 2026-11-30 (planner): OQ-47b decided (Tech Lead 2026-11-30): an off area stops the fetch and deletes nothing; the purge task is deleted (its key AIAD-269 now names the since task).
