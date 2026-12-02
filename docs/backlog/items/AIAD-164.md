---
key: AIAD-164
type: task
title: "Add run_curated_sql: sqlglot check, aiad_ai role, read-only, timeout,
  row cap, single statement"
status: done
parent: AIAD-49
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2140
---
## Goal
The tool parses model SQL with sqlglot (exactly one SELECT on `curated`, function allow-list of aggregate, date, string and math functions), then in one transaction sets the user's `app.*` settings as `aiad_app`, runs `SET LOCAL ROLE aiad_ai`, `SET TRANSACTION READ ONLY`, `statement_timeout = AI_SQL_TIMEOUT_MS`, `search_path = curated`, executes the SQL as exactly one statement and fetches at most `AI_SQL_ROW_CAP` (5,000) rows.

Brief: [docs/tasks/AIAD-164.md](../../tasks/AIAD-164.md) · Requirements: REQ-037, REQ-067, REQ-066 · Sprint: 2 · Branch: `feat/AIAD-164-tool-run-curated-sql`

## Areas likely touched
- `backend/src/aiad/agent/tools/run_curated_sql.py`, `agent/sql_guard.py`
- `backend/tests/agent/tools/test_run_curated_sql.py`, `test_sql_guard.py`

## Acceptance checks
- Given `SELECT 1; SET ROLE aiad_app`, when sqlglot is bypassed in a test and the executor runs it, then the driver raises and nothing runs (finding 3).
- Given `SELECT set_config('app.tenant_id','other',true)`, when sent, then the guard rejects it and, with the guard bypassed, Postgres returns "permission denied" (REQ-066, REQ-067).
- Given an INSERT or a SELECT on `core`, when sent, then it is rejected (REQ-037).
- Given a query that runs 11 s, when executed, then it stops at 10 s; given 6,000 result rows, then 5,000 return with a truncation flag.

## Dependencies
- AIAD-161
- AIAD-140

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Dependency on the parked AIAD-141 replaced (docs review 2026-11-30); see the Scope note in docs/tasks/AIAD-164.md.
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/170
- 2026-12-02 (orchestrator): in_review -> done
