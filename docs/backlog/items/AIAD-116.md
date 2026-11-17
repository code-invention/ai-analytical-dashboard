---
key: AIAD-116
type: task
title: Create app.tenant, tenant_group_map, user_account and web_session with
  RLS and seed the four tenants
status: done
parent: AIAD-63
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1130
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/47
---
## Goal
The `app` schema holds the tenant registry (`code-invention`, `ew-tec`, `futurebrains` with status `onboarding`/`live`, and `eval` with `is_eval`), the group map, user accounts and hashed web sessions, each with `tenant_id NOT NULL`, ENABLE + FORCE RLS and policies.

Brief: [docs/tasks/AIAD-116.md](../../tasks/AIAD-116.md) · Requirements: REQ-051, REQ-016, REQ-066, REQ-085 · Sprint: 1 · Branch: `feat/AIAD-116-app-tenant-user-session-tables`

## Areas likely touched
- `backend/migrations/versions/0002_app_tenancy.py`
- `backend/src/aiad/model/app.py` (SQLAlchemy models)
- `backend/tests/db/test_app_tables.py`

## Acceptance checks
- Given the migration, when it runs, then four tenants exist and EW-Tec and futurebrains have status `onboarding` (REQ-051, REQ-085).
- Given `aiad_app`, when it tries to INSERT into `tenant_group_map`, then Postgres rejects it.

## Dependencies
- AIAD-115

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (backend-engineer): backlog -> in_progress
- 2026-11-17 (orchestrator): in_progress -> in_review
- 2026-11-17 (claude-code): in_review -> done
