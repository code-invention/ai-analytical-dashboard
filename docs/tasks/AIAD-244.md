# AIAD-244: Carry the request ID into the worker, jobs and audit entries

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 1 (blocked by AIAD-160, Sprint 2; see Depends on)
**Risk:** risk:high — Adds an Alembic migration to `app.job`, a cross-tenant table with RLS exceptions, and writes to `app.audit_event`, the audit of personal data access. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-121, AIAD-115, AIAD-128, AIAD-160
**Branch:** `feat/AIAD-244-request-id-worker-jobs-audit` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The worker and the audit trail use the same request ID as the API. The worker entrypoint calls `configure_logging` and `bind_request_id`. A job or an audit entry stores `get_request_id()` when it is created. The worker binds the stored value again when it runs the job. Follow-up of AIAD-121 (REQ-070, REQ-077).

## Context
- Prerequisites, not in this repository yet when this brief was written (2026-11-17):
  - AIAD-128 builds `app.job`, the enqueue function (`backend/src/aiad/sync/queue.py`), the worker loop (`sync/worker.py`) and the worker entrypoint. `deploy/compose.yaml` runs the worker as `python -m aiad.worker`.
  - AIAD-160 builds `app.audit_event` (it has a request ID column) and the writer `backend/src/aiad/audit/writer.py`.
- Files to change or add:
  - The worker entrypoint from AIAD-128: call `configure_logging(settings.log_level)` once at start-up, before any other log line (as `backend/src/aiad/main.py` does for the API).
  - `backend/src/aiad/sync/queue.py`: the enqueue function stores `get_request_id()` on the job row.
  - `backend/src/aiad/sync/worker.py`: before a job runs, bind its stored request ID with `bind_request_id`; after it ends, remove the binding.
  - `backend/migrations/versions/00xx_job_request_id.py`: only if AIAD-128 did not add the column. A nullable `request_id text` column on `app.job` with `CHECK (request_id ~ '^[A-Za-z0-9._-]{1,64}$')`.
  - `backend/src/aiad/audit/writer.py`: fill the request ID column from `get_request_id()`, if AIAD-160 does not do it already.
  - Tests: `backend/tests/sync/test_job_request_id.py`, `backend/tests/audit/test_audit_request_id.py`.
- Interfaces to use (`backend/src/aiad/logging.py`, use only, do not change):
  - `configure_logging(level: str = "INFO") -> None`: JSON lines to stdout with the allow-list redaction filter.
  - `get_request_id() -> str | None`: the request ID bound for the current request (the `RequestIdMiddleware` binds it).
  - `bind_request_id(request_id: str) -> None`: binds the value to structlog context variables.
  - The filter keeps `request_id` only if it matches `[A-Za-z0-9._-]{1,64}`.
- `backend/src/aiad/tenancy/worker.py`: `run_job(engine, tenant_id, job)` runs a job in a tenant transaction as role `worker`. Keep using it.
- Requirement text: `docs/requirements.md` (`### REQ-070`, `### REQ-077`). Design: `docs/architecture.md` §5 (queue), §10 ("`X-Request-ID` from `web`, passed to jobs and audit entries").
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The worker runs `WORKER_CONCURRENCY` jobs at the same time. Bind the request ID inside the task that runs the job (asyncio context variables are per task), so one job never logs the ID of another job.
- A job without a stored request ID (for example one that APScheduler enqueued) gets a new `uuid.uuid4().hex` when it runs, so that its log lines still share one ID.
- Store only a value that matches `[A-Za-z0-9._-]{1,64}`; the database CHECK enforces it too.
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Jobs that the outbox dispatcher (AIAD-129) creates from events. They run outside a request; note it on the item if they need the ID.
- `frontend/nginx.conf` (AIAD-243) and changes to the redaction filter (AIAD-245).

## Done when
- [ ] Given a job that an API request created, when the worker runs it, then every log line of the job carries the request ID of that request.
- [ ] Given two jobs with different request IDs that run at the same time, then each job's log lines carry only its own request ID.
- [ ] Given an audit entry, then it stores the request ID of the request that caused it.
- [ ] Given the worker starts, then it logs JSON lines with the redaction filter (a test with a forbidden field such as `email` shows that the value is dropped).
- [ ] Tests: Integration tests against `AIAD_TEST_DATABASE_URL`; every new test carries `@pytest.mark.req("REQ-070")` or `@pytest.mark.req("REQ-077")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_job_request_id.py tests/audit/test_audit_request_id.py tests/test_logging.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-244 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
