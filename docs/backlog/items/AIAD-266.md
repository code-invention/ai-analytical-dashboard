---
key: AIAD-266
type: task
title: Restrict the MOCO sync to users, absences and time entries with a
  per-tenant area config
status: done
parent: AIAD-264
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1050
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/120
---
## Goal
The MOCO connector reads and stores only the MOCO areas that are on for the tenant (`app.connector.config.areas`); with no config, only users, absences and time entries. Time entries keep project and task ID and name only, and map without a synced MOCO project. The code of the other areas stays.

Brief: [docs/tasks/AIAD-266.md](../../tasks/AIAD-266.md) · Requirements: REQ-086, REQ-003, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-266-moco-scope-restriction`

## Areas likely touched
- `backend/src/aiad/connectors/moco/areas.py` (new), `connector.py`, `mapping.py`
- `backend/tests/connectors/moco/` (`conftest.py`, `test_people_time.py`, `test_projects_finance.py`, new `test_areas.py`)

## Acceptance checks
- Given no config, when backfill, incremental and reconcile run, then only the exact paths `/api/v1/users`, `/api/v1/schedules` and `/api/v1/activities` are requested (REQ-086).
- Given `projects` off, when a time entry syncs, then its project and task rows hold ID and name only (REQ-003).
- Given a bad config, when the run starts, then it fails closed and sends no request.
- Given an area switched off, when the sync and reconciliation run, then the fetch stops and the earlier records of that area stay (OQ-47b, decided).

## Dependencies
- AIAD-132
- AIAD-133

## Log
- 2026-11-30 (planner): created
- 2026-11-30 (planner): backlog -> ready
- 2026-11-30 (planner): Ranked first in Sprint 1: the Tech Lead enters the read-only MOCO API key only after this task is merged (Management MOCO scope, 2026-11-30).
- 2026-11-30 (planner): OQ-45, OQ-46 and OQ-47 decided (Tech Lead 2026-11-30): proposed defaults confirmed, and OQ-47b: an off area stops the fetch and deletes nothing; reconcile does not touch earlier records. The purge task is deleted (its key AIAD-269 now names the since task). Brief updated.
- 2026-11-30 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
