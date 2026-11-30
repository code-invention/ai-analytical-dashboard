# AIAD-164: Add run_curated_sql: sqlglot check, aiad_ai role, read-only, timeout, row cap, single statement

**Story:** AIAD-49 · **Requirement IDs:** REQ-037, REQ-067, REQ-066 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — AI database access to personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-161, AIAD-140
**Scope note (MOCO scope, Management 2026-11-30):** The dependency on the parked AIAD-141 is replaced by AIAD-140 (done). The tests run on the curated views that exist (AIAD-140 and synthetic data); the deferred revenue, forecast, margin and unbilled-hours views are not needed.
**Branch:** `feat/AIAD-164-tool-run-curated-sql` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
The tool parses model SQL with sqlglot (exactly one SELECT on `curated`, function allow-list of aggregate, date, string and math functions), then in one transaction sets the user's `app.*` settings as `aiad_app`, runs `SET LOCAL ROLE aiad_ai`, `SET TRANSACTION READ ONLY`, `statement_timeout = AI_SQL_TIMEOUT_MS`, `search_path = curated`, executes the SQL as exactly one statement and fetches at most `AI_SQL_ROW_CAP` (5,000) rows.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/tools/run_curated_sql.py`, `agent/sql_guard.py`
  - `backend/tests/agent/tools/test_run_curated_sql.py`, `test_sql_guard.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-037`, `### REQ-067`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Review finding 3 (PR #5): the executor must not allow multi-statement execution at the driver level, independent of sqlglot. With asyncpg (SQLAlchemy async default), `Connection.execute(sql)` without arguments uses the simple query protocol and runs several statements; use the extended protocol only (`conn.prepare(sql)` then `fetch`, or `fetch(sql, *args)`), never `execute()` or `exec_driver_sql()` without parameters for model SQL. With psycopg 3, use a server-side prepared execute with `prepare=True`. Document the chosen driver in the code comment.
- Reject `SET`, `RESET`, `SET ROLE`, every non-SELECT statement, `set_config`, `current_setting`, `pg_*`, `dblink`, `lo_*`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `SELECT 1; SET ROLE aiad_app`, when sqlglot is bypassed in a test and the executor runs it, then the driver raises and nothing runs (finding 3).
- [ ] Given `SELECT set_config('app.tenant_id','other',true)`, when sent, then the guard rejects it and, with the guard bypassed, Postgres returns "permission denied" (REQ-066, REQ-067).
- [ ] Given an INSERT or a SELECT on `core`, when sent, then it is rejected (REQ-037).
- [ ] Given a query that runs 11 s, when executed, then it stops at 10 s; given 6,000 result rows, then 5,000 return with a truncation flag.
- [ ] Tests: Parser tests over a table of hostile inputs; integration tests against Postgres; names contain REQ-037, REQ-067. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-037")`, or `REQ-037` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_run_curated_sql.py tests/agent/tools/test_sql_guard.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-164 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
