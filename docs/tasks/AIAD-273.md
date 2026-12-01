# AIAD-273: Finish a sync run that yields no final page: clear the stale cursor and run finish_run

**Story:** AIAD-20 · **Requirement IDs:** REQ-008, REQ-007, REQ-086, REQ-075 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (first data-side task; pull it into Sprint 1 if an Admin turns a MOCO area off before Sprint 2 starts)
**Risk:** risk:medium — Changes when a run clears its cursor and runs the run-end mapping and `people.match`. A wrong change can skip records or re-read them, but it adds no field, credential, migration or production config.
**Depends on:** AIAD-270 (adds `sync/hooks.py` and `finish_run`; PR #129)
**Blocks:** AIAD-272 (same files; do AIAD-273 first to avoid a conflict)
**Branch:** `fix/AIAD-273-finish-run-without-final-page` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
From the AIAD-270 re-review, new finding 2. After AIAD-270, `finish_run` runs only in the transaction of the page whose `next_cursor` is `None` (the `checkpoint` closure in `sync/backfill.py` and `sync/incremental.py`). A connector can end its iteration without that page. Example: a MOCO run resumes from a cursor `<entity>:<page>:<window>` whose area, and all later areas, are now off (the Admin changed `areas` with the AIAD-267 CLI), or all areas are off. Then:
1. `record_run` closes the run as `success`;
2. the cursor is not cleared, so every later run of that job type resumes from the same stale cursor and again yields nothing (a permanent no-op);
3. `finish_run` does not run: no `map_deferred_time_entries`, no `people.match`.
A success with no data also moves the `since` high-water mark of AIAD-269, so the gap is never read again.

## Goal
A run whose page iteration ends without a committed page that has `next_cursor = None` still clears its cursor and runs `finish_run`, in one transaction, before `record_run` closes the run as `success`. The fix lives in the generic run loop, so it covers MOCO, Jira and TeamOS.

## Context
- Files to change:
  - `backend/src/aiad/sync/backfill.py` (`run_backfill`) and `backend/src/aiad/sync/incremental.py` (`run_incremental`). Both have the same loop: `async with record_run(...) as counts: async for page in connector.<kind>(...): ... await run_job(engine, tenant_id, checkpoint)`. Inside `checkpoint`, `after is None` executes `_CLEAR_CURSOR` and `finish_run(session, tenant_id, source)`.
  - Tests: `backend/tests/sync/test_backfill.py`, `backend/tests/sync/test_incremental.py` (the fake connector is `backend/tests/sync/fake.py`).
- Design (planner default; the reviewer checks it):
  1. Keep a local flag `finished = False`. Set it to `True` when a `checkpoint` with `after is None` commits (set it after `run_job` returns, not inside the closure, so a rolled-back page does not set it).
  2. After the `async for` loop ends normally (still inside `record_run`), if `finished` is `False`, run one more `run_job` transaction that executes `_CLEAR_CURSOR` and `finish_run(session, tenant_id, source)`.
  3. An exception in the loop must not reach step 2: the run fails and keeps its cursor, as today.
  4. Put the shared part in one helper (for example `sync/hooks.py` `close_run(session, tenant_id, source, clear_cursor)`), so the backfill and the incremental loops do not get two copies. Each module keeps its own `_CLEAR_CURSOR` SQL (the `job_type` differs).
- `SyncPage` contract (`backend/src/aiad/sync/contract.py`): "`next_cursor` is checkpointed after the page; None ends the run." A normal end of iteration means the connector has no more data, so the cursor is no longer valid.
- MOCO area filtering (AIAD-266): `backend/src/aiad/connectors/moco/connector.py` `_run` skips entities whose area is off. Do not change the connector: the generic fix covers it. Read it to build the test case.
- High-water mark (AIAD-269, `_HIGH_WATER_MARK` in `sync/incremental.py`): a `success` row counts. After this fix, a success with no data is still a correct success, because the cursor is cleared and the next run starts fresh.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-008`, `### REQ-007`, `### REQ-086`, `### REQ-075`). Design: `docs/architecture.md` §5, §5.1.

## Constraints
- No migration and no new table or column.
- The cursor clear and `finish_run` stay in one transaction, so a failure in `finish_run` keeps the cursor and fails the run (as the `finish_run` docstring states).
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 150 changed lines (S).
- Stack per ADR-001; no new dependency.

## Out of scope
- A failed `app.sync_run` row for setup failures (AIAD-272).
- Mapping Jira and TeamOS records into `core` (AIAD-274).
- Any change to the MOCO, Jira or TeamOS connectors.

## Done when
- [ ] Given a stored backfill cursor and a connector that yields no page, when the backfill runs, then the cursor row is gone, `finish_run` ran once (the run-end hook was called and one `people.match` job exists for MOCO), and the run row is `success` (REQ-007).
- [ ] Given the same for an incremental run, then the same holds for the `incremental` cursor (REQ-008).
- [ ] Given a MOCO connector with all areas off (`areas` config with every area `false`) and a stored cursor, when the incremental runs, then the cursor is cleared and the next run starts without a cursor (REQ-086).
- [ ] Given a normal run whose last page has `next_cursor = None`, when it ends, then `finish_run` ran exactly once (no second call from the new path).
- [ ] Given `finish_run` raises in the closing transaction, when the run ends, then the cursor stays and the run row is `failed`.
- [ ] Tests: integration tests with the fake connector; names or marks carry REQ-008 or REQ-007 (`@pytest.mark.req("REQ-008")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_backfill.py tests/sync/test_incremental.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-273 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
