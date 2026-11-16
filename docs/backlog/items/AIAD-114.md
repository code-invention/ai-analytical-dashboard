---
key: AIAD-114
type: task
title: Create database roles, schemas and the set_config revoke with Alembic
status: done
parent: AIAD-78
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1110
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/29
---
## Goal
Alembic runs as `aiad_owner` and creates schemas `raw`, `core`, `curated`, `app`, `agent`, the roles `aiad_app`, `aiad_worker`, `aiad_ai`, `aiad_curated_owner` with the grants of architecture §3.3, and revokes EXECUTE on `pg_catalog.set_config(text,text,boolean)` from PUBLIC (grant to `aiad_app`, `aiad_worker`, `aiad_owner` only).

Brief: [docs/tasks/AIAD-114.md](../../tasks/AIAD-114.md) · Requirements: REQ-066, REQ-067, REQ-016 · Sprint: 1 · Branch: `feat/AIAD-114-db-roles-schemas`

## Areas likely touched
- `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/versions/0001_roles_schemas.py`
- `deploy/db-init/01-roles.sh` (creates login roles from `AIAD_*_DB_PASSWORD` at first start)
- `backend/tests/db/test_roles.py`
- `backend/tests/db/test_migration_heads.py` (one Alembic head; PR #6 review finding 5)

## Acceptance checks
- Given `aiad_ai`, when it calls `set_config('app.tenant_id', 'x', true)`, then Postgres returns "permission denied" (REQ-066, REQ-067).
- Given the roles, when a test lists `pg_roles`, then only `aiad_owner` has `rolbypassrls`.
- Given the revisions in `backend/migrations/versions/`, when the backend tests run in CI, then a test fails if `alembic heads` shows more than one head.

## Dependencies
- AIAD-104

## Log
- 2026-11-10 (planner): created
- 2026-11-12 (orchestrator): From the PR #17 review: backend/Dockerfile copies only .venv into the runtime stage, so the migrate service has no alembic.ini or migrations/. COPY them into the runtime stage here (or in AIAD-110) and check that docker compose run --rm migrate works.
- 2026-11-12 (orchestrator): backlog -> in_progress
- 2026-11-12: in_progress -> in_review
- 2026-11-16: PR #29 is about 505 changed lines, over the 400-line goal. About 280 lines are tests and fixtures that the three review rounds asked for. Not split, because the roles and their tests belong together (orchestrator, 2026-11-16).
- 2026-11-16: in_review -> done
