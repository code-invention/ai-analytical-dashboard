---
key: AIAD-115
type: task
title: Set tenant, user and roles per transaction in the API and the worker
status: in_review
parent: AIAD-78
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1120
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/45
---
## Goal
Every database transaction of the API (FastAPI dependency) and the worker (job wrapper) starts with `set_config('app.tenant_id'|'app.user_id'|'app.roles', :v, true)`; no code path opens a session without it.

Brief: [docs/tasks/AIAD-115.md](../../tasks/AIAD-115.md) · Requirements: REQ-066 · Sprint: 1 · Branch: `feat/AIAD-115-tenant-context-per-transaction`

## Areas likely touched
- `backend/src/aiad/tenancy/context.py` (TenantContext dataclass, `tenant_session()` async context manager)
- `backend/src/aiad/tenancy/deps.py` (FastAPI dependency)
- `backend/src/aiad/tenancy/worker.py` (job wrapper: `app.roles = 'worker'`)
- `backend/tests/tenancy/test_context.py`

## Acceptance checks
- Given a transaction with settings that ends, when the same pooled connection runs a query without settings, then a RLS-protected table returns 0 rows (pool test, REQ-066).
- Given a request without a tenant context, when a repository opens a session, then it raises an error before any SQL runs.

## Dependencies
- AIAD-114

## Notes
- Follow-up for the planner (review finding, out of scope here): after a local `set_config` ends, `current_setting('app.tenant_id', true)` returns `''`, not NULL, on a reused connection. Isolation then relies on no row having `tenant_id = ''`. Proposed: `CHECK (tenant_id <> '')` on tenant tables, or `NULLIF(current_setting('app.tenant_id', true), '')` in the policies. Correct `docs/architecture.md` section 3.2 line 111 ("A missing setting gives NULL") in the same change.

## Log
- 2026-11-10 (planner): created
- 2026-11-17: backlog -> in_progress
- 2026-11-17 (orchestrator): in_progress -> in_review
