# AIAD-351: Stop a reconcile that would delete more than a set share of a source's rows (mass-delete guard in the worker)

**Story:** AIAD-21 · **Requirement IDs:** REQ-009, REQ-010, REQ-057, REQ-058, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 311)
**Risk:** risk:high — The change decides when the reconcile deletes stored records from `raw`, `core`, the knowledge index and the curated tables (personal data: people, time entries, absences). A wrong check deletes data that the source still has, or keeps data that an Admin excluded (REQ-057). It also adds a worker setting (production config). No migration, no auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014). `deploy/compose.yaml` is an always-check path: name it in the PR as FYI.
**Depends on:** none (AIAD-349 is related, not a dependency)
**Branch:** `feat/AIAD-351-reconcile-mass-delete-guard` off `development`

## Goal
A reconcile that would delete more than `RECONCILE_MAX_DELETE_PERCENT` (default 20) of the stored rows of any entity of a source stops before it deletes them. It writes a failed `app.sync_run` row with a clear reason and the counts. A reconcile job that carries the ID of a stopped run as an Admin confirmation (AIAD-352 queues it) deletes the rows, but only up to the counts that the stopped run recorded.

## Context
Tech Lead decision 2026-12-07 (main session): a reconcile that would delete more than 20% of a source's rows stops. The threshold is configurable. When it stops, it writes a failed `sync_run` with a clear reason. An Admin confirms through the admin API, and then the reconcile proceeds. The guard must cover the TeamOS case where the configured database ID is wrong, or points to an empty or wrong database.

### Why the TeamOS case needs a check per entity
- `TeamOsConnector.reconcile()` (`backend/src/aiad/connectors/teamos/connector.py:72-76`) lists every page that the Notion search returns (`_run`, line 133). It does not query the configured database.
- `_records` (line 166) makes a `project` record only when `parent.database_id` equals `projectsDatabaseId`, and the `client` records only from project pages (`_named_clients`). Every other page becomes a `document` only.
- So, with a wrong, empty or other database ID, the listing still returns all documents, but no project and no client. The reconcile then deletes 100% of the TeamOS projects and clients, but 0% of the documents. A check on the total rows of the source can stay below 20% in that case.
- Thus the guard checks each entity of the source (Tech Lead 2026-12-07 via main session: the check runs per entity type, confirmed). An entity that would lose more than the threshold stops the whole run. This also covers the source total: if no entity loses more than the threshold, the total cannot lose more.
- If the Notion integration loses access to the workspace, the search returns nothing, and all three entities lose 100%. The guard stops that case too.

### Files to change
- `backend/src/aiad/sync/reconcile.py`: the guard (see "Design").
- `backend/src/aiad/sync/runs.py`: `RunCounts` gets a field `run_id: uuid.UUID | None = None`, and `record_run` sets it after the insert and before it yields. Backfill and incremental runs are not changed by this. The handler needs the run ID for its log line, and AIAD-352 works with the ID of the stopped run.
- `backend/src/aiad/config.py`: `reconcile_max_delete_percent: int = Field(20, ge=1, le=100)` in `Settings` (env `RECONCILE_MAX_DELETE_PERCENT`).
- `backend/src/aiad/worker.py`: `build_registry` passes `settings.reconcile_max_delete_percent` to `make_reconcile_handler`.
- `deploy/compose.yaml`: the `worker` service gets `RECONCILE_MAX_DELETE_PERCENT: ${RECONCILE_MAX_DELETE_PERCENT:-20}`, next to `RECONCILE_CRON`. The default is required: the `.env` files on the VM do not have the new name yet, so without `:-20` Compose passes an empty string, `Settings` rejects it for an integer, and the worker fails to start at the next deploy.
- `deploy/.env.example`: add the line `RECONCILE_MAX_DELETE_PERCENT=20` next to `SYNC_POLL_INTERVAL_MINUTES`. The file is a public example and holds no secret. If the agent sandbox denies the read of `.env*` files, append the one line with `printf 'RECONCILE_MAX_DELETE_PERCENT=20\n' >> deploy/.env.example`, then check with `git diff deploy/.env.example` that only that line changed, and say so in the PR. Never read, write or create any other `.env` file (the VM files are IT Operations files).
- `docs/architecture.md` §12, table "worker": a row `RECONCILE_MAX_DELETE_PERCENT` | | 20.
- `docs/runbook.md`, section "Nightly reconciliation (AIAD-154)": the guard, the stopped run, and how to read it (see "Done when").
- Tests: `backend/tests/sync/test_reconcile.py`, `backend/tests/sync/test_build_registry.py`, `backend/tests/test_config.py`, `backend/tests/test_compose_reconcile_env.py` (new), `backend/tests/sync/test_runs.py` (the `run_id` field).

### Existing code to use (read these)
- `run_reconcile`, `_purge`, `_stale`, `make_reconcile_handler` in `backend/src/aiad/sync/reconcile.py`. `_STORED` already reads every stored row of an entity with its `settled` flag, so the stored count needs no new query.
- `record_run` and `RunCounts` in `backend/src/aiad/sync/runs.py`. It writes the run row in its own transactions. On an exception it closes the row as `failed` with `error` = the exception class name, and it writes `counts.by_entity` into `app.sync_run.counts`.
- `app.sync_run` (migration `backend/migrations/versions/0008_sync_tables.py`): `status` is `running`, `success` or `failed`; `error` is set exactly when the status is `failed`; `error` holds a class name only (REQ-077). `aiad_worker` may `SELECT`, `INSERT` and `UPDATE` it under the tenant policy.
- `queue.fail` in `backend/src/aiad/sync/queue.py` retries a failed job with backoff. `process()` in `backend/src/aiad/sync/worker.py` calls it for every exception that a handler raises.
- `aiad data-status` (`backend/src/aiad/ops/data_status.py`) shows `lastRuns.reconcile.error` per connector in the Dev deploy summary. A class name passes its `_safe` filter.
- The excluded-pages list: `backend/src/aiad/admin/excluded_pages.py`. An added page queues a reconcile with the dedupe key `reconcile:notion` (the same key as the nightly job).

## Design
1. `run_reconcile(engine, tenant_id, source, open_connector, *, max_delete_percent: int, confirmed_run_id: uuid.UUID | None = None)`. The keyword is required, so no caller can forget the guard.
2. In the purge transaction, `_purge` first computes, per listed entity, `stored` (all rows of the entity in `raw.record`) and `stale` (the settled rows that the listing does not return, as today). Excluded TeamOS pages are not part of `stale` for the guard (see 4).
3. The guard trips when, for any entity, `stored > 0`, `stale * 100 > stored * max_delete_percent`, and `stale >= MIN_DELETE_ROWS` (a code constant, 5) or `stale == stored`. The comparison is in integers. (Tech Lead 2026-12-07 via main session: Q1 b: the guard ignores an entity when fewer than 5 rows would go, unless all of its rows would go.)
4. Excluded pages (REQ-057; decided, Tech Lead 2026-12-07 via main session: Q2 a): an Admin excluded them on purpose, and they can hold HR data. They never count toward the share, and their purge always runs, also when the guard trips. When the guard trips, `_purge` deletes only the excluded page IDs (same code path as today), commits, and returns a result that says "stopped". It does not raise inside the purge transaction, because that rolls back the excluded-page purge.
5. After the purge transaction, `run_reconcile` (still inside `record_run`) writes for each entity `counts.by_entity[entity]` = `{"stored": n, "toDelete": m, "deleted": d}`, where `d` counts the excluded pages that it purged. Then it raises `MassDeleteStopped(run_id=counts.run_id, entities=...)` (a new `Exception` subclass in `reconcile.py` that carries the run ID from `RunCounts.run_id` and the per-entity counts). `record_run` closes the row as `failed` with `error = 'MassDeleteStopped'`. The class name is the clear reason; it holds no record content (REQ-077).
6. `make_reconcile_handler(engine, open_connector, max_delete_percent)` catches `MassDeleteStopped`, logs `reconcile_stopped` (tenant, source, the run ID from the exception, per-entity counts; no source ID), and returns. The job ends `done`. A retry would only stop again and write more failed runs.
7. Confirmation: the handler reads `job.payload.get("confirmedRunId")` and passes it as `confirmed_run_id`. In the purge transaction, `_purge` reads that run (`app.sync_run`, same tenant and source, `job_type = 'reconcile'`, `error = 'MassDeleteStopped'`). The guard then lets an entity pass when its new `stale` count is not larger than the `toDelete` count of that entity in the stopped run. A larger count, an unknown run, or a run of another source stops the run again (new failed row). Then a confirmation is never a blank check: it allows what the Admin saw, not more.
8. The Tech Lead decided Q1 to Q3 (see "Tech Lead decisions"). Q1 is step 3, Q2 is step 4. Q3 is not built here: in this task a deselected Jira project trips the guard like any other change, and an Admin confirms with AIAD-352 ("Confirm the cleanup" in Manage, AIAD-382). AIAD-383 adds the confirmed-deselect rule after the dialog exists.
9. Keep the current safety rules of the module docstring. Add the guard to the docstring.

## Constraints
- No migration and no new column: the reason is the `error` class name, and the counts are in `counts` (jsonb).
- The setting is not a secret. Name: `RECONCILE_MAX_DELETE_PERCENT`, integer 1 to 100, default 20. `Settings` rejects other values at start-up (fail fast).
- The guard runs for every source and every trigger: the nightly schedule, `POST /api/admin/connectors/{source}/sync` with `kind: reconcile`, a config change (`PUT /api/admin/connectors/{source}`) and an excluded-page add. A deselected Jira project trips the guard in this task; AIAD-383 adds the confirmed-deselect rule (Q3 b).
- An entity that the connector does not return stays out of the guard and out of the purge (OQ-47 b, REQ-009 notes).
- No source ID, title or name in the log, the run row or the PR.
- The existing tests in `test_reconcile.py` delete more than 20% of small synthetic sets. Pass `max_delete_percent=100` in those tests, through one helper, so that their behaviour stays the same.
- Synthetic data only in tests and fixtures (ADR-008, REQ-078). No real tenant name, Notion ID or database ID.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator. The split point: the confirmation (Design step 7) and its tests become their own PR.
- Stack per ADR-001; no new dependency.

## Out of scope
- The admin API that shows a stopped run and queues the confirmed reconcile: AIAD-352.
- The UI for the confirmation: "Confirm the cleanup" in the Manage panel (AIAD-382, REQ-095).
- The confirmed-deselect rule (Q3 b): AIAD-383, after the dialog that carries "Change what to sync".
- Validation of the TeamOS config: AIAD-349.
- Anything else; note it as a comment on the item.

## Tech Lead decisions (2026-12-07)
Tech Lead 2026-12-07 via main session: the check per entity type is confirmed, and Q1 to Q3 are decided.
- **Q1, minimum row count. Decided (b).** The guard ignores an entity when fewer than 5 rows would go, unless all of its rows would go. Example: 2 of 6 absences (33%) go, so the run continues; 3 of 3 go, so the run stops. Design step 3.
- **Q2, excluded pages when the guard stops a run. Decided (a).** Purge the excluded pages anyway (REQ-057). Design step 4.
- **Q3, a deselected Jira project. Decided (b), split out.** The deselect warning of the dialog counts as the confirmation, for the deselected projects only. The PR #263 review noted that this dialog does not exist yet, so the rule lands with AIAD-383, which depends on the Manage panel ("Change what to sync"). Until then, a deselect stops the run, and an Admin confirms with AIAD-352 or "Confirm the cleanup" in Manage.

## Done when
- [ ] Given 30 stored `jira/issue` rows and a listing without 9 of them (30%), when the reconcile runs with the default threshold, then no row is deleted, `app.sync_run` has one row with `status = 'failed'`, `error = 'MassDeleteStopped'` and `counts -> 'issue'` = `{"stored": 30, "toDelete": 9, "deleted": 0}`, and the handler returns without an error, so the job ends `done` and is not retried (REQ-009, REQ-058).
- [ ] Given the same data and a listing without 6 rows (20%), when the reconcile runs, then the 6 rows are deleted as today (REQ-009). The sizes keep at least 5 rows to delete, so the Q1 minimum does not change these checks.
- [ ] TeamOS wrong database: given stored TeamOS `project`, `client` and `document` rows and a fake connector that lists all documents but no project and no client, when the reconcile runs, then nothing is deleted and the run is `MassDeleteStopped` (REQ-009, REQ-010).
- [ ] TeamOS empty workspace: given a listing with no row for any of the three entities, then nothing is deleted and the run is `MassDeleteStopped` (REQ-009).
- [ ] Given an excluded page and a listing that trips the guard, when the reconcile runs, then the excluded page leaves `raw`, `core` and `core.document_chunk`, the other stale rows stay, and the run is `MassDeleteStopped` (REQ-057).
- [ ] Given an excluded page that holds more than the threshold of the TeamOS documents, and a listing that has every other page, then the reconcile deletes it and ends `success` (REQ-057).
- [ ] Given a stopped run with `toDelete` = 9 for `issue`, when a reconcile runs with `confirmedRunId` = that run and the listing misses the same 9 rows, then it deletes them and ends `success`. When the listing misses 10 rows, it deletes nothing and writes a new `MassDeleteStopped` run. When `confirmedRunId` is unknown or belongs to another source, it deletes nothing (REQ-009).
- [ ] Q1 (decided b): given 6 stored rows of an entity and a listing without 2 of them, then the 2 rows are deleted; given 3 stored rows and a listing without all 3, then the run is `MassDeleteStopped` (REQ-009).
- [ ] Q3 split: given 10 stored issues, 5 of them in a project that is no longer in `projects`, and a listing without those 5 (50%), then the run is `MassDeleteStopped` and deletes nothing; an AIAD-352 confirmation of that run deletes the 5 issues (REQ-010). The confirmed-deselect rule comes with AIAD-383.
- [ ] Given a stopped run, then its `run_id` in the log line equals `app.sync_run.id` of the failed row (REQ-058).
- [ ] Given `RECONCILE_MAX_DELETE_PERCENT=50`, then a 30% delete runs; given `0` or `101`, then `Settings` raises (REQ-009).
- [ ] `deploy/compose.yaml` has `RECONCILE_MAX_DELETE_PERCENT: ${RECONCILE_MAX_DELETE_PERCENT:-20}` in the `worker` service. A new test `backend/tests/test_compose_reconcile_env.py` reads the file with `yaml.safe_load` and asserts that exact value, with the `:-20` default (REQ-009). `pyyaml` is in the backend environment; CI runs `deploy/tests/` without a YAML parser, so the test goes in `backend/tests/`.
- [ ] `build_registry` passes the setting to the reconcile handler; `test_build_registry.py` passes.
- [ ] `docs/runbook.md` ("Nightly reconciliation") explains: the guard and its setting; `lastRuns.reconcile.error = MassDeleteStopped` in the deploy summary; the counts in `app.sync_run.counts`; that the excluded pages are still purged; that an Admin confirms through the admin API (AIAD-352); the Q1 minimum rule as built; and that a Jira deselect stops until an Admin confirms.
- [ ] Tests: integration tests against Postgres (the `test_reconcile.py` fixtures) and unit tests for the setting. Every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py tests/sync/test_build_registry.py tests/sync/test_runs.py tests/test_config.py tests/test_compose_reconcile_env.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-351 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
