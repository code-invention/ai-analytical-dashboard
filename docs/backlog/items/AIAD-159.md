---
key: AIAD-159
type: task
title: Own the LangGraph checkpointer tables in schema agent through Alembic,
  with RLS on the thread_id prefix
status: done
parent: AIAD-52
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2090
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/155
---
## Goal
Review finding 4 (PR #5), own task. The `agent` schema tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) are created by an Alembic migration that runs as `aiad_owner`, copied from the DDL of the pinned `langgraph-checkpoint-postgres` version; `aiad_owner` owns them; `aiad_app` has only SELECT, INSERT, UPDATE, DELETE; RLS limits rows to `thread_id LIKE current_setting('app.tenant_id') || ':' || current_setting('app.user_id') || ':%'`.

Brief: [docs/tasks/AIAD-159.md](../../tasks/AIAD-159.md) · Requirements: REQ-040, REQ-066, REQ-016 · Sprint: 2 · Branch: `feat/AIAD-159-checkpointer-tables-ownership`

## Areas likely touched
- `backend/migrations/versions/0017_agent_checkpointer.py`
- `backend/src/aiad/agent/checkpointer.py` (factory; never calls `setup()`)
- `backend/tests/agent/test_checkpointer_tables.py`

## Acceptance checks
- Given `aiad_app`, when it runs `CREATE TABLE agent.x()`, then Postgres rejects it.
- Given user A of tenant 1, when it reads checkpoints, then it sees only threads with prefix `1:A:` (REQ-040, REQ-066).
- Given the pinned library, when the drift test runs, then it passes.

## Dependencies
- AIAD-114
- AIAD-115

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (backend-engineer): in_review -> done
