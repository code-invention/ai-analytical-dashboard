# AIAD-159: Own the LangGraph checkpointer tables in schema agent through Alembic, with RLS on the thread_id prefix

**Story:** AIAD-52 · **Requirement IDs:** REQ-040, REQ-066, REQ-016 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration and RLS for chat data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-114, AIAD-115
**Branch:** `feat/AIAD-159-checkpointer-tables-ownership` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
Review finding 4 (PR #5), own task. The `agent` schema tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) are created by an Alembic migration that runs as `aiad_owner`, copied from the DDL of the pinned `langgraph-checkpoint-postgres` version; `aiad_owner` owns them; `aiad_app` has only SELECT, INSERT, UPDATE, DELETE; RLS limits rows to `thread_id LIKE current_setting('app.tenant_id') || ':' || current_setting('app.user_id') || ':%'`.

## Context
- Files to change or add:
  - `backend/migrations/versions/0017_agent_checkpointer.py`
  - `backend/src/aiad/agent/checkpointer.py` (factory; never calls `setup()`)
  - `backend/tests/agent/test_checkpointer_tables.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-040`, `### REQ-066`, `### REQ-016`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- The application never calls `AsyncPostgresSaver.setup()`; a test asserts that `aiad_app` has no CREATE on schema `agent`.
- The library version is pinned; a test compares the table columns with the library's expected migrations and fails on drift, so an upgrade needs a new Alembic migration.
- ENABLE + FORCE RLS on all four tables.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `aiad_app`, when it runs `CREATE TABLE agent.x()`, then Postgres rejects it.
- [ ] Given user A of tenant 1, when it reads checkpoints, then it sees only threads with prefix `1:A:` (REQ-040, REQ-066).
- [ ] Given the pinned library, when the drift test runs, then it passes.
- [ ] Tests: Integration tests; names contain REQ-040, REQ-066. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-040")`, or `REQ-040` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/agent/test_checkpointer_tables.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-159 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
