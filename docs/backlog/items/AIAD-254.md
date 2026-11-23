---
key: AIAD-254
type: task
title: "Fix the two Alembic heads: chain 0005 after 0004"
status: done
parent: AIAD-62
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1185
---
## Goal
`development` has one Alembic head again, so CI and the Dev deploy are green. Brief: `docs/tasks/AIAD-254.md`.

## Areas likely touched
`backend/migrations/versions/0005_auth_session_functions.py`, a test that asserts a single head.

## Acceptance checks
- `alembic heads` prints one head (0005); upgrade and downgrade run through the full chain on PostgreSQL 16.
- CI `backend` job and the Dev deploy are green after the merge.

## Dependencies
AIAD-118, AIAD-122 (both done).

## Log
- 2026-11-23 (orchestrator): created
- 2026-11-23 (orchestrator): in_review -> done
