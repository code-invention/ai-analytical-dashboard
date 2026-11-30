# AIAD-270: Wire the sync worker: register sync.backfill and sync.incremental with per-source connector factories

**Story:** AIAD-20 · **Requirement IDs:** REQ-007, REQ-008, REQ-075, REQ-086, REQ-057, REQ-011 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Starts real syncs of personal data with the stored source credentials and adds production worker config. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-138 (incremental handler and schedules), AIAD-269 (`since` high-water mark), AIAD-266 (`load_areas`), AIAD-137, AIAD-131, AIAD-136, AIAD-139 (done)
**Branch:** `feat/AIAD-270-sync-worker-wiring` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Why
The sync core, the backfill handler (AIAD-137), the incremental handler (AIAD-138) and the MOCO, Jira and TeamOS connectors exist, but no worker code builds a connector. `backend/src/aiad/worker.py` registers only `aggregate.refresh` and `people.match`, and the API starts with an empty `connector_factories` map (the Admin test-connection call answers 501). So no real sync runs: the first real Code Invention backfill (M2) and the IT Operations memory review (AIAD-149) wait for this task. The review notes on AIAD-137, AIAD-138, AIAD-133, AIAD-136 and AIAD-139 all point here.

## Goal
The worker registers `sync.backfill` and `sync.incremental` with one `open_connector(tenant_id, source)` that builds the MOCO, Jira or TeamOS connector from the tenant's stored credentials and config. MOCO pages are mapped into `core` after the raw write. A finished MOCO or Jira run queues `people.match`. The Admin test-connection call uses the same factories.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/factories.py` (new): one `ConnectorFactory` per source (`moco`, `jira`, `notion`) and `make_open_connector(engine, settings) -> OpenConnector`.
  - `backend/src/aiad/worker.py`: add `"sync.backfill": make_backfill_handler(engine, open_connector)` and `"sync.incremental": make_incremental_handler(engine, open_connector)` to the registry. The registry is a module constant today; build it in `main()` (or a `build_registry(engine, settings)` function) because the handlers need the engine.
  - `backend/src/aiad/main.py`: the container starts the API with `uvicorn aiad.main:create_app --factory` (`backend/Dockerfile`), so `create_app()` gets no arguments and `connector_factories` is empty today. When the argument is `None`, use the factories of `sync/factories.py`; tests keep passing their own map.
  - `backend/src/aiad/sync/backfill.py`, `sync/incremental.py`: a post-page hook for the MOCO mapping (see Design 4), and the `people.match` enqueue at run end (Design 5).
  - Tests: `backend/tests/sync/test_factories.py` (new), `backend/tests/sync/test_worker.py`, `backend/tests/sync/test_backfill.py`, `backend/tests/sync/test_incremental.py`.
- Existing interfaces to use (do not rebuild them):
  - `OpenConnector = Callable[[str, str], AbstractAsyncContextManager[Connector]]` (`sync/backfill.py`).
  - `make_backfill_handler(engine, open_connector)` (`sync/backfill.py`), `make_incremental_handler(engine, open_connector)` (`sync/incremental.py`, AIAD-138).
  - `ConnectorSetup(source, base_url, credentials, budget)` and `ConnectorFactory` (`admin/connectors.py`). Move both to `sync/factories.py` and import them in `admin/connectors.py`, so `sync` does not import `admin`.
  - `load_credentials(session, key, tenant_id, source)` and `parse_key` (`sync/credentials.py`); `Settings.credentials_encryption_key`.
  - `app.connector.config` (jsonb; `baseUrl`, Jira project selection, MOCO `areas`). `_fixed_base_url(source)` in `admin/connectors.py` gives the fixed host for Notion.
  - `SourceClient` and `validate_base_url` (`sync/http.py`); `budget_for(settings, limit=..., window_seconds=...)` (`sync/budget.py`).
  - Constructors: `MocoConnector(client, *, areas=...)` (AIAD-266), `JiraConnector(client, projects, *, sprint_field=...)`, `TeamosConnector(client, load_excluded, *, projects_database_id, clients_database_id)`.
  - `load_areas(session, tenant_id)` (`connectors/moco/areas.py`, AIAD-266).
  - `map_moco(session, tenant_id, records)` and `map_deferred_time_entries(...)` (`connectors/moco/mapping.py`).
  - `enqueue(...)` (`sync/queue.py`); `people.match` handler (`model/people_matching.py`).
- Item comments with the review notes: AIAD-137 (register `sync.backfill`), AIAD-138 (budget per tenant and source; TeamOS fail-closed loader; `people.match` trigger; MOCO `areas`), AIAD-133 (call `map_moco` after `write_raw`).
- Requirement text: `docs/requirements.md` (`### REQ-007`, `### REQ-008`, `### REQ-075`, `### REQ-086`, `### REQ-057`, `### REQ-011`). Design: `docs/architecture.md` §5 (connectors and queue), §8 (security), §12 (env vars).
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
1. `make_open_connector(engine, settings)` returns an async context manager per job. In one short tenant transaction (`run_job`), it reads the credentials, `app.connector.config` and, for MOCO, `load_areas()`. Then it closes the transaction and builds the client and the connector; the network calls hold no database connection.
2. One `RequestBudget` per `(tenant_id, source)` for the life of the worker process, shared by backfill and incremental jobs (AIAD-130 note on AIAD-138).
3. Fail closed. No credentials, a credential that cannot be decrypted, a bad base URL, a bad MOCO area config, or an unknown source: the job fails with the error class only (no secret, no config value in the log), and no request is sent. TeamOS: the excluded-pages loader reads `app.excluded_page` under the tenant context; if the tenant context is missing, it raises and stops the run (AIAD-136 review note (2)). Zero rows with a valid tenant context is a valid empty list.
4. MOCO mapping: after each MOCO page is written with `write_raw`, call `map_moco(session, tenant_id, records)` in the same transaction, then `map_deferred_time_entries(...)` at run end. Add this as an optional `after_page` hook on the source (only MOCO sets it), not as MOCO code inside the generic run loop. Jira and TeamOS mapping into `core` is not part of this task (see Out of scope).
5. At the end of a successful MOCO or Jira run (backfill or incremental), enqueue `people.match` for the tenant with the dedupe key `people.match:<tenant_id>` (AIAD-139 note on AIAD-138).
6. The `since` high-water mark is in `run_incremental` (AIAD-269); this task only passes the connector.

## Constraints
- No migration. No new environment variable unless a test proves it is needed; if so, add it to `deploy/.env.example` and architecture §12 is a follow-up comment for the solution architect.
- Never log credentials, config values or record content. Log the source, the tenant ID and the error class only.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078); tests use the call recorder and fake source servers, never a real source.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows. Split point: (1) factories and registry; (2) MOCO `after_page` mapping hook and the `people.match` trigger.
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The `since` computation (AIAD-269).
- The nightly reconciliation job `sync.reconcile` (AIAD-154).
- HubSpot (AIAD-153).
- Mapping Jira and TeamOS records from `raw` into `core`. If no task covers it when you start, add a comment on this item and tell the Orchestrator.
- Any change to which MOCO areas are read (AIAD-266, AIAD-267).

## Done when
- [ ] Given a tenant with MOCO, Jira and TeamOS credentials and config, when a `sync.backfill` job and then a `sync.incremental` job run for each source, then the call recorder shows read-only requests to that source and `app.sync_run` holds a `success` row per job (REQ-007, REQ-008).
- [ ] Given the default MOCO area config, when the MOCO backfill runs through the worker, then only the exact paths `/api/v1/users`, `/api/v1/schedules` and `/api/v1/activities` are requested (exact path match; no request to `/api/v1/users/employments`), and `core.person` and `core.time_entry` hold the synthetic records (REQ-086).
- [ ] Given no credentials, an undecryptable credential or a bad area config, when the job runs, then it fails with the error class only and sends no request.
- [ ] Given a TeamOS job without a tenant context for the excluded-pages loader, when it runs, then it stops before the first request (REQ-057).
- [ ] Given a backfill and an incremental job for the same tenant and source, when both run, then they use the same `RequestBudget` (REQ-011).
- [ ] Given a successful MOCO or Jira run, when it ends, then one `people.match` job is queued for the tenant; a second run before it starts queues no duplicate.
- [ ] Given the API built by `create_app()` without arguments (as in the container), when an Admin calls test-connection for `moco`, then the answer is not 501.
- [ ] Tests: integration tests with the database, the call recorder and fake source servers; names contain the requirement IDs (`@pytest.mark.req("REQ-007")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-270 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
