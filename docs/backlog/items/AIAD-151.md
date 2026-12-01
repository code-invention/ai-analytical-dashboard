---
key: AIAD-151
type: task
title: Add the inactive employee, team lead and client RLS policies and prove
  they stay inactive
status: done
parent: AIAD-66
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2010
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/135
---
## Goal
Review finding 6 (PR #5), own task. Policies for `employee` (`person_id = app.person_id`), `team_lead` (`team_id = ANY(app.team_ids)`) and `client` (`client_id = ANY(app.client_ids)`) exist on the business tables that the curated views read, and three controls keep the roles inactive in v1.

Brief: [docs/tasks/AIAD-151.md](../../tasks/AIAD-151.md) · Requirements: REQ-054, REQ-066 · Sprint: 2 · Branch: `feat/AIAD-151-inactive-role-policies`

## Areas likely touched
- `backend/migrations/versions/0014_inactive_role_policies.py`
- `backend/src/aiad/auth/roles.py` (role enum)
- `backend/tests/isolation/test_inactive_roles.py`

## Acceptance checks
- Given synthetic test users for employee, team lead and client (set directly in the DB test fixture), when they query every curated view, then each sees only rows inside its scope (REQ-054).
- Given an attempt to insert `role = 'employee'` into `tenant_group_map`, when it runs, then the CHECK constraint rejects it.
- Given the frontend route table, when the test lists routes, then no route exists for these roles.
- Given Admin-only and Management users, when the isolation suite runs again, then their row counts are unchanged by the new policies.

## Dependencies
- AIAD-140
- AIAD-266
- AIAD-120

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Dependency on the parked AIAD-141 replaced (docs review 2026-11-30); see the Scope note in docs/tasks/AIAD-151.md.
- 2026-12-01 (backend-engineer): backlog -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
