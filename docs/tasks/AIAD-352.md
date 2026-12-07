# AIAD-352: Let an Admin review and confirm a stopped reconcile through the admin API

**Story:** AIAD-21 · **Requirement IDs:** REQ-009, REQ-010, REQ-058, REQ-095, REQ-002 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 312)
**Risk:** risk:high — The endpoint lets an Admin release a delete of stored records (personal data) that the mass-delete guard stopped. A wrong check lets a non-Admin, another tenant or a stale confirmation release a mass delete. It is an authorization path on the Admin API. No migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-351, AIAD-367
**Branch:** `feat/AIAD-352-confirm-stopped-reconcile` off `development`

## Goal
An Admin sees the newest stopped reconcile of a source, with the number of rows per entity that it would delete. The Admin confirms it with one call. The API then queues a reconcile job that carries the stopped run's ID, and the worker (AIAD-351) deletes up to the counts that the Admin saw.

## Context
Tech Lead decision 2026-12-07 (main session): a reconcile that would delete more than 20% (configurable) of a source's rows stops and writes a failed `sync_run` with a clear reason. An Admin confirms through the admin API, and then the reconcile proceeds. AIAD-351 builds the guard in the worker. Read `docs/tasks/AIAD-351.md` first, section "Design".

The contract from AIAD-351 that this task uses:
- A stopped run is an `app.sync_run` row with `job_type = 'reconcile'`, `status = 'failed'` and `error = 'MassDeleteStopped'`. `counts` holds per entity `{"stored": n, "toDelete": m, "deleted": d}`.
- A `sync.reconcile` job with `payload = {"source": <internal source>, "confirmedRunId": "<run uuid>"}` deletes up to the `toDelete` counts of that run. Without `confirmedRunId`, the guard applies as usual.

Admins cannot find a run ID today: `GET /api/admin/sync-runs` is in `docs/api/openapi.yaml` (REQ-058) but has no implementation. So this task adds a small read endpoint for the stopped run.

### Files to change
- `backend/src/aiad/admin/connectors.py`: two endpoints (see "API").
- `docs/api/openapi.yaml`: the two paths, under the tag `admin-connectors`, with the `Csrf` parameter on the POST (as `POST /api/admin/connectors/{source}/sync`).
- `docs/runbook.md`, section "Nightly reconciliation (AIAD-154)": how an Admin confirms a stopped run.
- Tests: `backend/tests/admin/test_reconcile_confirm.py` (new).

### Existing code to use (read these)
- `_known_source` (API name `teamos` → internal `notion`), `INTERNAL_TO_API`, `SYNC_JOBS["reconcile"]` (job kind `sync.reconcile`, lane `high`), `queue_sync` and `put_config` in `backend/src/aiad/admin/connectors.py`. Use the same dedupe key `reconcile:{source}` as `queue_sync`, so that two reconcile jobs of one source never run at the same time.
- `AdminContext` (`backend/src/aiad/auth/guards.py`) and `TenantSession` (`backend/src/aiad/tenancy/deps.py`): the Admin role and the tenant context. `problem()` in `backend/src/aiad/auth/session.py` for Problem Details answers.
- `enqueue` in `backend/src/aiad/sync/queue.py`: it returns `False` when an open job with the same dedupe key exists.
- `app.sync_run`: `aiad_app` may `SELECT` it; the RLS policy `admin_read` limits it to Admin and Management of the tenant (migration `0008_sync_tables.py`). The `SyncRun` model is in `backend/src/aiad/model/sync.py`.
- Test patterns: `backend/tests/admin/test_sync_trigger.py` (Admin client, CSRF, job rows) and `backend/tests/admin/conftest.py`.

## API
- `GET /api/admin/connectors/{source}/reconcile/stopped`
  - 200 when the newest reconcile run of the source (by `started_at`) is a stopped run: `{"runId": "<uuid>", "startedAt": "<date-time>", "entities": {"<entity>": {"stored": n, "toDelete": m}}}`.
  - 404 when the newest reconcile run is not a stopped run, or no reconcile run exists.
  - 404 for an unknown source (as `_known_source`).
- `POST /api/admin/connectors/{source}/reconcile/confirm`, body `{"runId": "<uuid>"}` (`extra="forbid"`).
  - 202 `{"queued": true}`: the run is the newest reconcile run of this source and tenant, and it is a stopped run. The API queues `sync.reconcile` on the `high` lane with `payload = {"source": <internal>, "confirmedRunId": "<runId>"}` and `dedupe_key = "reconcile:<internal source>"`.
  - 404: no such run in this tenant (RLS hides other tenants), or a run of another source.
  - 409 "This run is not the newest stopped reconcile of the source.": the run is not a stopped run, or a newer reconcile run exists.
  - 409 "A reconcile for this source is already queued. Confirm again after it ends.": `enqueue` returned `False`. The API does not change the open job.
  - 409 "Save credentials for this source first." when the source has no credentials (as `queue_sync`).
  - 422 for a body that is not a UUID.
- Both endpoints need the Admin role of the tenant. A Management user gets 403, as on the other admin endpoints.
- The POST logs `reconcile_confirmed` with tenant, source and run ID. No user name, no source ID.

## Constraints
- No migration, no new grant or policy, no new setting.
- The API never deletes data itself. Only the worker job deletes.
- Use the API source name (`teamos`) in the path and the internal name (`notion`) in the payload and the dedupe key, as `queue_sync` does.
- Synthetic data only in tests (ADR-008, REQ-078). No real tenant name, Notion ID or database ID.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Stack per ADR-001; no new dependency.

## Out of scope
- The guard and the confirmed run in the worker: AIAD-351.
- The UI: "Confirm the cleanup" in the Manage panel (AIAD-382, REQ-095 changed by Tech Lead 2026-12-07 via main session: Q4 a). The full `GET /api/admin/sync-runs` history (REQ-058, not planned here).
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given a stopped run as the newest reconcile run of `jira`, when an Admin calls `GET .../jira/reconcile/stopped`, then the answer is 200 with the run ID and the `stored` and `toDelete` counts per entity (REQ-058).
- [ ] Given a newest reconcile run that ended `success`, then the GET answers 404 (REQ-058).
- [ ] Given that stopped run, when an Admin calls `POST .../jira/reconcile/confirm` with its ID, then the answer is 202 and `app.job` has one `sync.reconcile` row on the `high` lane with `payload = {"source": "jira", "confirmedRunId": "<id>"}` and `dedupe_key = 'reconcile:jira'` (REQ-009, REQ-010).
- [ ] Given `teamos` in the path, then the payload and the dedupe key say `notion` (REQ-010).
- [ ] Given an older stopped run (a newer reconcile run exists), a run of another source, or a run of another tenant, when an Admin confirms it, then the answer is 409, 404 and 404, and no job row is added (REQ-009).
- [ ] Given an open `reconcile:jira` job, when an Admin confirms, then the answer is 409 and the open job is unchanged (REQ-009).
- [ ] Given a Management user, then both endpoints answer 403; given no CSRF header, then the POST is refused as on the other admin POSTs (REQ-009).
- [ ] End-to-end: given a stopped run from a real `run_reconcile` call with a fake connector (AIAD-351), when an Admin confirms through the API and the job runs through `queue.claim()` and `process()` with the registry handler, then the stale rows are gone and the new run ends `success` (REQ-009).
- [ ] Given a confirmation, then one `admin_change` audit row with `tool_name = connector.cleanup_confirmed` and `source=<name>` exists, written with the helper `backend/src/aiad/admin/audit.py` of AIAD-367 (REQ-095, REQ-002).
- [ ] `docs/api/openapi.yaml` lists both paths with their answers; the existing OpenAPI checks pass.
- [ ] `docs/runbook.md` ("Nightly reconciliation") explains the two calls for an Admin.
- [ ] Tests: API integration tests against Postgres. Every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_reconcile_confirm.py tests/admin/test_sync_trigger.py tests/sync/test_reconcile.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-352 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
