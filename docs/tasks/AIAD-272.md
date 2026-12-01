# AIAD-272: Record a failed app.sync_run row when the connector setup fails before the run starts

**Story:** AIAD-20 · **Requirement IDs:** REQ-058, REQ-063, REQ-001 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Touches the credential failure path (only the exception class is stored, never a value), but adds no field, credential, migration or production config.
**Depends on:** AIAD-270 (adds `sync/factories.py`; PR #129), AIAD-273 (same files: `sync/backfill.py`, `sync/incremental.py`)
**Blocks:** AIAD-201 (sync overview API) and AIAD-209 (failed-sync alert) read the rows this task writes; they do not wait for it, but their tests should include a setup failure once it is merged.
**Branch:** `fix/AIAD-272-sync-run-on-setup-failure` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
From the AIAD-270 review, finding 8. The worker handlers call `open_connector(tenant_id, source)` before `run_backfill` / `run_incremental`, and `record_run` (which inserts the `app.sync_run` row) runs only inside those functions. `open_connector` raises before any request on purpose (fail closed): no stored credentials, a credential that cannot be decrypted (`CredentialError`), a missing `account` for Jira, a bad MOCO `areas` config or bad Jira/TeamOS config (`ValueError`), a bad base URL (`InvalidBaseUrlError`), an unknown source (`UnknownSourceError`). Today such a failure writes no `app.sync_run` row; only `app.job.last_error` has it. The Admin sync overview (REQ-058) and the failed-sync alert (REQ-063, AIAD-209) read `app.sync_run`, so a revoked or broken credential stays invisible there.

## Goal
Every `sync.backfill` and `sync.incremental` job writes one `app.sync_run` row, also when the connector setup fails. A setup failure gives a `failed` row whose `error` holds the exception class name only, and no request leaves the process.

## Context
- Files to change:
  - `backend/src/aiad/sync/backfill.py`: `run_backfill(engine, tenant_id, source, connector)` and `make_backfill_handler(engine, open_connector)`.
  - `backend/src/aiad/sync/incremental.py`: `run_incremental(...)` and `make_incremental_handler(...)`.
  - Tests: `backend/tests/sync/test_backfill.py`, `backend/tests/sync/test_incremental.py`, `backend/tests/sync/test_factories.py` (AIAD-270 added it; it has fixtures for stored credentials).
- Interfaces:
  - `record_run(engine, tenant_id, source, job_type)` (`backend/src/aiad/sync/runs.py`): an async context manager. It inserts a `running` row, and on exit sets `success` or `failed` with `error = type(exc).__name__`. It re-raises the exception.
  - `OpenConnector = Callable[[str, str], AbstractAsyncContextManager[Connector]]` (`sync/backfill.py`).
- Order matters (planner default; the reviewer checks it):
  1. `start` transaction: `_CLOSE_ORPHANS` (sets older `running` rows of this job type to `failed`), read the cursor, and for the incremental the `since` mark. This must run **before** the new row is inserted, or `_CLOSE_ORPHANS` closes the new row.
  2. `record_run(...)` inserts the new `running` row.
  3. Inside `record_run`: `open_connector(...)`, then the page loop.
  So the handler passes `open_connector` (not an open connector) to the run function, and the run function opens the connector inside `record_run`. Change the signatures of `run_backfill` / `run_incremental` to take `open_connector`, and update their callers and tests. Keep `connector.describe()` after the open.
- High-water mark (AIAD-269, `_HIGH_WATER_MARK`): a failed row in the chain after the last success makes the next `since` earlier (more overlap, never a gap). That is the intended behaviour; the idempotent raw upsert absorbs the overlap.
- The job queue retries a failed job (`backend/src/aiad/sync/queue.py`). Each attempt writes its own `failed` row. That is correct: each row is one attempt.
- Logging: only the exception class, never a value (REQ-070, REQ-077). `record_run` already stores `type(exc).__name__`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-058`, `### REQ-063`). Design: `docs/architecture.md` §5 and §10 (observability).

## Constraints
- No migration and no new column.
- No request to the source when the setup fails (assert with the call recorder `backend/tests/sync/recorder.py`).
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). No secret or credential value in the repository, logs, the `error` column or this PR.
- One PR into `development`, Conventional Commits, under 150 changed lines (S).
- Stack per ADR-001; no new dependency.

## Out of scope
- The alert e-mail (AIAD-209) and the sync overview API (AIAD-201).
- A user-facing message per error class (AIAD-201 / AIAD-202 decide the text).
- The run with no final page (AIAD-273).

## Done when
- [ ] Given no stored credentials for MOCO, when a `sync.incremental` job runs, then one `app.sync_run` row exists with `status = 'failed'`, `job_type = 'incremental'` and `error = 'CredentialError'`, and the recorder shows no request (REQ-058).
- [ ] Given a credential that cannot be decrypted (wrong key), when a `sync.backfill` job runs, then one `failed` row with `error = 'CredentialError'` exists and no request is sent (REQ-058, REQ-063).
- [ ] Given a bad MOCO `areas` config, when a job runs, then the row has `error = 'ValueError'` and no request is sent.
- [ ] Given an older `running` row of the same job type (a killed worker), when the next run starts, then the older row is `failed` with `error = 'Interrupted'` and the new row has its own status (the new row is not closed as an orphan).
- [ ] Given valid credentials, when a run succeeds, then exactly one `success` row exists (no extra row from the new path).
- [ ] Given a failed setup, when the `error` column and the captured logs are read, then they hold no credential value.
- [ ] Tests: integration tests; names or marks carry REQ-058 (`@pytest.mark.req("REQ-058")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_backfill.py tests/sync/test_incremental.py tests/sync/test_factories.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-272 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
