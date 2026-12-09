# AIAD-275: Persist the worker request budget: wire on_budget to save_budget for the sync overview

**Story:** AIAD-20 · **Requirement IDs:** REQ-011, REQ-058 · **Labels:** backend · **Estimate:** S · **Sprint:** 3 (rank 2913.5, sprint-3 planning 2026-12-09)
**Risk:** risk:low — Writes request counters (no personal data, no credential) to an existing table; no migration, no production config.
**Depends on:** AIAD-270 (adds `sync/factories.py`; PR #129)
**Blocks:** none. AIAD-201 is done and its cards do not show the budget (`docs/tasks/AIAD-201.md`, line 31); this task closes the REQ-011 gap that no worker run writes `app.source_budget`.
**Branch:** `feat/AIAD-275-persist-worker-budget` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
Gap found in AIAD-270. `make_open_connector` in `backend/src/aiad/sync/factories.py` keeps one `RequestBudget` per (tenant, source) for the life of the worker process. `SourceClient` (`backend/src/aiad/sync/http.py`) accepts `on_budget: Callable[[BudgetSnapshot], Awaitable[None]]` and calls it after each response and around each 429 wait. `save_budget(engine, tenant_id, source, snapshot)` (`backend/src/aiad/sync/budget.py`) upserts `app.source_budget`. Nothing connects them: the factories build `SourceClient` without `on_budget`, so worker runs never update `app.source_budget`, and the sync overview (REQ-058, AIAD-201) cannot show the budget of a tenant and source (REQ-011: "AIAD tracks the request budget per tenant and source").

## Goal
While a worker sync runs, `app.source_budget` holds a recent snapshot of the budget of that tenant and source, and the final snapshot is saved when the connector closes.

## Context
- Files to change:
  - `backend/src/aiad/sync/factories.py`: add an optional field `on_budget: Callable[[BudgetSnapshot], Awaitable[None]] | None = None` to `ConnectorSetup`; pass `setup.on_budget` to `SourceClient(...)` in `moco_factory`, `jira_factory` and `notion_factory`; in `make_open_connector`, build the callback for the (tenant, source) and save one last snapshot when the `open_connector` context closes (also on error, in a `finally`).
  - Tests: `backend/tests/sync/test_factories.py` (AIAD-270), `backend/tests/sync/test_budget.py` (has `save_budget` tests and a `_snapshot` helper).
- Interfaces:
  - `RequestBudget.snapshot() -> BudgetSnapshot(window_limit, window_seconds, requests_in_window, remaining, throttled_until)`.
  - `save_budget(engine, tenant_id, source, snapshot)`: one short tenant transaction (`run_job`), upsert on `(tenant_id, source)`.
  - Table `app.source_budget` (model `SourceBudget` in `backend/src/aiad/model/sync.py`).
- Write rate (planner default; the reviewer checks it): `on_budget` is called after every request, and a database write per request doubles the work of a backfill. Throttle in the callback: save when at least `BUDGET_SAVE_INTERVAL_SECONDS = 5` (module constant) passed since the last save of that (tenant, source), or when `throttled_until` changed (a 429 wait must show at once). Use an injectable clock (`time.monotonic` by default) so tests need no sleep.
- Failure: a failed budget save must not fail the sync run. Catch `Exception`, log `budget_save_failed` with the exception class only, and continue. The final save in the `finally` follows the same rule and must not hide the run's own exception.
- The Admin test-connection path (`backend/src/aiad/admin/connectors.py`, `test_connector`) keeps its own budget in the API process and does not save it. Do not change it.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-011`, `### REQ-058`). Design: `docs/architecture.md` §5.

## Constraints
- No migration and no new table or column.
- No credential, header or URL in the logs (REQ-070).
- Synthetic data only in tests (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 150 changed lines (S).
- Stack per ADR-001; no new dependency.

## Out of scope
- Showing the budget in the API or UI (AIAD-201, AIAD-202).
- Real per-source limits instead of `DEFAULT_LIMIT` / `DEFAULT_WINDOW_SECONDS` (a later task when the sources document their limits).
- Logging the budget per run in `app.sync_run` (REQ-011 last criterion; AIAD-201 decides whether the overview needs it).

## Done when
- [ ] Given a worker sync that sends 3 requests through a recorder-backed client, when the connector closes, then `app.source_budget` for that tenant and source holds `requests_in_window = 3` and the configured `window_limit` and `window_seconds` (REQ-011).
- [ ] Given a 429 with `Retry-After`, when the client waits, then a snapshot with `throttled_until` set is saved before the wait ends (REQ-011).
- [ ] Given 20 requests within 5 seconds (frozen clock), when the run ends, then `save_budget` ran at most twice (one throttled save plus the final save).
- [ ] Given `save_budget` raises, when the run continues, then the run ends `success` and the log holds `budget_save_failed` with the class name only.
- [ ] Given two tenants, when both sync, then each has its own `app.source_budget` row (RLS: each row has its own `tenant_id`).
- [ ] Tests: integration tests; names or marks carry REQ-011 (`@pytest.mark.req("REQ-011")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_factories.py tests/sync/test_budget.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-275 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
