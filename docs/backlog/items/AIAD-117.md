---
key: AIAD-117
type: task
title: Create core tables for clients, projects, people, teams, contracts,
  absences, time and finance with RLS
status: done
parent: AIAD-28
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1140
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/51
---
## Goal
`core.client`, `project`, `task`, `person`, `person_identity`, `team`, `team_member`, `employment_contract`, `absence` (dates + "absent" only), `time_entry`, `budget`, `invoice`, `planned_billing`, `internal_cost_rate` exist with `tenant_id NOT NULL`, ENABLE + FORCE RLS, the tenant + Management read policy and the `aiad_worker` write policies.

Brief: [docs/tasks/AIAD-117.md](../../tasks/AIAD-117.md) · Requirements: REQ-016, REQ-066, REQ-053, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-117-core-people-time-finance-tables`

## Areas likely touched
- `backend/migrations/versions/0003_core_people_time.py`
- `backend/src/aiad/model/core.py`
- `backend/src/aiad/model/policies.py` (helpers that emit the standard policies)
- `backend/tests/db/test_core_policies.py`

## Acceptance checks
- Given an Admin-only context (`app.roles = 'admin'`), when it selects from any of these tables, then 0 rows return (REQ-053).
- Given `pg_policies` for these tables, when a test lists them, then no policy has `cmd = 'ALL'`.

## Dependencies
- AIAD-115

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (backend-engineer): ready -> in_progress
- 2026-11-17 (backend-engineer): in_progress -> in_review
- 2026-11-18 (backend-engineer): Review round 2 note: the policy SQL is inline in migration 0003 and does not use aiad/model/policies.py. Migrations must not change when shared code changes. Later briefs: do not ask for the helper in 0003 again.
- 2026-11-18 (tech-lead): The Tech Lead accepts the PR size (about 760 changed lines, above the 400-line aim). The work stays one PR: one migration with its policies.
- 2026-11-18 (orchestrator): in_review -> done
