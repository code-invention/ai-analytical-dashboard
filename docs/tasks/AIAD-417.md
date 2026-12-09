# AIAD-417: Close the registry link races: a double link, an orphan link after a delete, and a link-delete deadlock

**Story:** AIAD-29 · **Requirement IDs:** REQ-017 · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 2914)
**Risk:** risk:high — adds an Alembic migration that replaces three SECURITY DEFINER functions which write `core.source_ref` (data migration). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-404 is done)
**Branch:** `fix/AIAD-417-registry-link-races` off `development` · **Approx. changed lines:** 340 (tests included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details and the review history: `docs/backlog/items/AIAD-417.md`.

## Goal
One source record has at most one link of one entity type, also when two Admins act on it at the same moment. No `core.source_ref` row points to a deleted registry record. A link and a delete of the same registry record never deadlock.

## Context
- Why: only `core.admin_link_registry_record` (migration 0042) takes the advisory link lock. `core.admin_decide_link_suggestion` (accept branch, migration 0027, `_DECIDE`) and `core.admin_create_registry_record` (source branch, migration 0030, `_CREATE`) do not take it, so a link through them and a link through 0042 can both succeed (race 1). `core.admin_delete_registry_record` (migration 0030, `_DELETE`, about lines 215-240) runs `DELETE FROM core.source_ref` before it locks the registry row. Under READ COMMITTED it does not see a link that is not committed yet, waits on the link's `FOR KEY SHARE`, and then deletes the client. The new `core.source_ref` row stays (race 2, `entity_id` has no foreign key). When a pending suggestion names the record, a link and a delete take their locks in opposite orders and the delete gets 40P01 (race 3).
- Files to change or add:
  - `backend/migrations/versions/<NNNN>_registry_link_locks.py` (new): the next free revision; `/sprint` gives the number and `down_revision` in the delegation message (AIAD-381 takes 0046, so expect 0047 or later). Use the `_HEAD`, `_TENANT`, `_ROLE` and `_REQUIRE_ADMIN` pattern of 0042.
    - `CREATE OR REPLACE FUNCTION core.admin_decide_link_suggestion`: in the accept branch, take `pg_advisory_xact_lock(hashtextextended(concat_ws('|', 'link', v_tenant, <type>, <source>, <source_id>), 0))` before the insert, and return the "already linked" code when a `core.source_ref` row for that source record exists. Keep the return codes of 0027.
    - `CREATE OR REPLACE FUNCTION core.admin_create_registry_record`: in the source branch, take the same lock before the insert into `core.source_ref`, and keep the existing "already linked" check after the lock.
    - `CREATE OR REPLACE FUNCTION core.admin_delete_registry_record`: lock the registry row first (`SELECT ... FROM core.client|core.project ... FOR UPDATE`), then delete from `core.source_ref` and `core.link_suggestion`, then delete the row. The `FOR UPDATE` conflicts with the link's `FOR KEY SHARE`, so the delete waits for the link to commit, and its `DELETE FROM core.source_ref` then sees the new row.
    - Keep each signature, owner, `SECURITY DEFINER`, `search_path` and the grants. `CREATE OR REPLACE` keeps the grants; check them in a test.
    - Downgrade: restore the earlier bodies. Import the SQL strings from the 0027 and 0030 modules (`importlib.import_module`, the file names start with a digit), do not copy them.
  - `backend/tests/admin/test_registry.py`: add the race tests next to `test_req017_a_delete_that_starts_while_a_link_is_in_flight_waits_for_its_commit` (about line 527). That test expects a `lock timeout` today; change it to the fixed behaviour. Use the existing two-connection helpers (`_app_conn`, `_LINK_SQL`, `_registry`, `_company`).
  - `backend/tests/admin/test_links.py`: only if a suggestion-accept test needs the new "already linked" code.
- Interfaces: no API change. The 409 "Already linked" of `POST /api/admin/link-suggestions/{id}/decision` and of the registry create endpoint already exist (`backend/src/aiad/admin/links.py`, `backend/src/aiad/admin/registry.py`); map the "already linked" code of the accept branch to that 409 if `links.py` does not do it yet.
- The comment in 0042 (about lines 41-42, "KEY SHARE makes a delete that starts after this point wait") is true after this fix. Do not replace `core.admin_link_registry_record` only for its comment. Explain the lock order in the header docstring of the new migration.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-008 (synthetic data). Requirement text: `docs/requirements.md`, `### REQ-017`.

## Constraints
- Row-level security per tenant: the functions read the tenant only from `app.tenant_id`. The lock key includes the tenant.
- No new table, column or grant.
- Tests at the database level with two connections (marker `integration`, `AIAD_TEST_DATABASE_URL`). The second call waits without a lock timeout and then finishes. Each new test fails on `development` without the fix: show this in the PR body (test output before and after).
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If the diff passes 400 lines, stop and ask the Orchestrator to split race 1 from races 2 and 3.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- An unlink function or an unlink API.
- Repair of orphan rows that exist already on Dev (none is known). If the engineer finds a way to detect them, note it on the item.
- Any frontend change.

## Done when
- [ ] Race 1: given a pending suggestion for source record h3 to client C2, when Admin A accepts it in an open transaction and Admin B links h3 to client C1 through `core.admin_link_registry_record`, then exactly one call returns 0 and the other returns the "already linked" code; `core.source_ref` holds one row for h3 (REQ-017). The same with `core.admin_create_registry_record` (source branch) in place of the accept.
- [ ] Race 2: given Admin A links a record to C1 in an open transaction, when Admin B deletes C1 and A commits, then the delete returns 0 and `SELECT count(*) FROM core.source_ref WHERE entity_id = C1` is 0 (REQ-017).
- [ ] Race 3: given a pending suggestion that names the record, when a link and a delete of the same client run at the same time, then both finish and neither gets 40P01. Run the test 5 times in a loop in one test run.
- [ ] Each new test fails without the fix (PR body shows it).
- [ ] The grants of the three functions are unchanged (a test reads `has_function_privilege`).
- [ ] `alembic downgrade -1` and `alembic upgrade head` both pass; `alembic heads` shows one head.
- [ ] Tests carry `@pytest.mark.req("REQ-017")`; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_registry.py tests/admin/test_links.py tests/isolation` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-417 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
