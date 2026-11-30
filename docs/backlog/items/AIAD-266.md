---
key: AIAD-266
type: task
title: Restrict the MOCO sync to users, absences and time entries with a
  per-tenant area config
status: ready
parent: AIAD-264
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1050
---
## Goal
The MOCO connector reads and stores only the MOCO areas that are on for the tenant (`app.connector.config.areas`); with no config, only users, absences and time entries. Time entries keep project and task ID and name only, and map without a synced MOCO project. The code of the other areas stays.

Brief: [docs/tasks/AIAD-266.md](../../tasks/AIAD-266.md) · Requirements: REQ-086, REQ-003, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-266-moco-scope-restriction`

## Areas likely touched
- `backend/src/aiad/connectors/moco/areas.py` (new), `connector.py`, `mapping.py`
- `backend/tests/connectors/moco/` (`conftest.py`, `test_people_time.py`, `test_projects_finance.py`, new `test_areas.py`)

## Acceptance checks
- Given no config, when backfill, incremental and reconcile run, then only `/users`, `/schedules` and `/activities` are requested (REQ-086).
- Given `projects` off, when a time entry syncs, then its project and task rows hold ID and name only (REQ-003).
- Given a bad config, when the run starts, then it fails closed and sends no request.

## Dependencies
- AIAD-132
- AIAD-133

## Log
- 2026-11-30 (planner): created
- 2026-11-30 (planner): backlog -> ready
- 2026-11-30 (planner): Ranked first in Sprint 1: the Tech Lead enters the read-only MOCO API key only after this task is merged (Management MOCO scope, 2026-11-30).
