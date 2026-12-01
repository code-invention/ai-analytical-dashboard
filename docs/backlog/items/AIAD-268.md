---
key: AIAD-268
type: task
title: Keep the MOCO user role on the person (OQ-45)
status: done
parent: AIAD-15
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1070
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/126
---
## Goal
The MOCO user sync keeps the role name on `core.person.role` (REQ-003 "users (names, teams, roles)"; OQ-45 decided, Tech Lead 2026-11-30).

Brief: [docs/tasks/AIAD-268.md](../../tasks/AIAD-268.md) · Requirements: REQ-003, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-268-moco-user-role`

## Areas likely touched
- `backend/migrations/versions/<next>_person_role.py`, `backend/src/aiad/model/core.py`
- `backend/src/aiad/connectors/moco/connector.py`, `mapping.py`; `backend/tests/connectors/moco/`

## Acceptance checks
- Given a user with a role, when the sync runs, then `core.person.role` holds the role name and raw holds only `role.name` (REQ-003).
- Given a user without a role, when the sync runs, then `role` is NULL.

## Dependencies
- AIAD-266

## Log
- 2026-11-30 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01: ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
