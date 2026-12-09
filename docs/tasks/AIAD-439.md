# AIAD-439: Seed test credentials with a helper instead of the deprecated PUT credentials endpoint (tests only)

**Story:** AIAD-360 · **Requirement IDs:** REQ-002, REQ-070 · **Labels:** backend · **Estimate:** S · **Sprint:** 3 (rank 2908.4)
**Risk:** risk:medium — tests only: no production code, no migration, no change of the API. But the changed tests prove the credential rules (REQ-002, REQ-070), and a wrong set-up can hide a lost assertion. Not risk:high, because no credential path of the product changes. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-381 (in flight; it changes `connectors.py` and the admin tests, and adds the Manage API)
**Blocks:** AIAD-434 (the endpoint removal)
**Branch:** `test/AIAD-439-seed-credentials-helper` off `development` · **Approx. changed lines:** 140 (23 set-up sites with AIAD-381; under 400) · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 planning, review round 2 of PR #327: split out of AIAD-434, because the full removal is about 410 changed lines).

## Goal
The backend tests that only need stored credentials as a set-up store them with one test helper. They do not call the deprecated `PUT /api/admin/connectors/{source}/credentials`. No test changes what it proves. After this task, only the tests of the old endpoint itself call it (13 call sites on `development` at 1880eaf6; AIAD-434 removes them).

## Context
- The counts below are snapshots, not fixed facts. AIAD-381 is open, and its tests still change. Search again at build time, after AIAD-381 has merged: `grep -rn -A1 "\.put(" backend/tests | grep -E "/credentials|CREDS"`. The search finds `PUT` calls only; the `DELETE .../credentials` calls of AIAD-381 are not in scope.
- Call sites of `PUT .../credentials` in `backend/tests` on `development` at 1880eaf6: 29 in 7 files.
  - Set-up only, changed by this task (16 on `development` at 1880eaf6):
    - `backend/tests/admin/test_credentials.py`: lines 257, 281, 298, 331 and 389 (5).
    - `backend/tests/admin/test_connector_config.py`: lines 103, 156, 206, 241, 257 and 290 (6).
    - `backend/tests/admin/test_sync_overview.py`: lines 87 and 214 (2).
    - `backend/tests/admin/test_reconcile_confirm.py`: line 86 (1).
    - `backend/tests/admin/test_first_import.py`: line 60 (1).
    - `backend/tests/admin/test_sync_trigger.py`: line 12 (1).
    - With AIAD-381: `backend/tests/admin/test_connector_manage.py` (new in PR #328 (AIAD-381) at 7f27609c) has 7 more set-up calls (lines 45, 76, 122, 136, 195, 205 and 265) and 4 `client.delete(f"{JIRA}/credentials")` calls. The 7 set-up calls are in scope of this task: about 23 set-up sites in all. Some of these tests read audit rows with `_rows` (for example the last row, or no row for tenant B); check each after the change. The DELETE calls stay.
  - Tests of the old endpoint itself, not changed by this task (13; AIAD-434 removes or moves them):
    - `test_credentials.py`: lines 161, 175, 191, 214, 228, 231, 242, 243, 364 and 370.
    - `backend/tests/admin/test_connector_audit.py`: lines 24, 26 and 67 (these tests read the audit rows that the endpoint writes).
  - Line numbers can move after AIAD-381. Search again before you start (see above), and check each site: a call is "set-up only" when the test asserts nothing about the endpoint's own effects (its status code as a guard is fine; an audit row or a stored `baseUrl` that the test reads is not).
- The helper. Put it in a new module `backend/tests/admin/credentials_helper.py` (preferred: a plain function is easier to import than a fixture in `conftest.py`):
  - `async def seed_credentials(engine: AsyncEngine, tenant_id: str, source: str, values: Mapping[str, str], base_url: str | None = None) -> None`.
  - It opens `aiad.tenancy.context.tenant_session(engine, TenantContext(tenant_id, "u-1", ("admin",)))`, so RLS applies as in the API.
  - It calls `aiad.sync.credentials.save_credentials(session, parse_key(KEY), tenant_id, source, values)` with the test key `KEY` of `test_credentials.py`.
  - For a source without a fixed host (`aiad.sync.factories.fixed_base_url(source) is None`: MOCO and Jira), it merges `{"baseUrl": base_url}` into `app.connector.config`, as `put_credentials` in `backend/src/aiad/admin/connectors.py` (about lines 126-175) does today. Copy that upsert.
  - `source` is the internal name: `notion` for TeamOS (the API says `teamos`; see line 389).
  - The helper writes no audit row. The old endpoint writes `connector.access_saved`. If a changed test counts audit rows after the set-up, adjust that count and say so in the PR body.
- Shared names. Every importer of `admin.test_credentials` needs them: eight files on `development` at 1880eaf6, nine with AIAD-381. Search again: `grep -rln "from admin.test_credentials import" backend/tests`.
  - On `development` at 1880eaf6: `test_connector_audit.py`, `test_connector_config.py`, `test_connector_connect.py`, `test_first_import.py`, `test_prebuilt_dashboards.py`, `test_reconcile_confirm.py`, `test_sync_overview.py`, `test_sync_trigger.py`. AIAD-381 adds `test_connector_manage.py`.
  - The names: `A`, `B`, `API_TOKEN`, `KEY`, `OK`, `BODY`, `CREDS`, `_app`, `_client`, `_stored`, `_Factory`, `_COOKIES`.
  - Rule: these names stay in `test_credentials.py` with the same meaning. This task does not delete or rename them. It can stop to import `BODY` and `CREDS` in a file that no longer needs them. A move of the shared names to the helper module is allowed only if the same PR updates every importer; the default is no move.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-009 (credential storage), ADR-008 (synthetic data). Requirement text: `docs/requirements.md`, `### REQ-002`, `### REQ-070`.

## Constraints
- Tests only: no change in `backend/src/`, `docs/api/openapi.yaml` or a migration.
- Do not delete, weaken or skip an assertion. Count the assertions of each changed test before and after; the counts are equal, apart from an audit-row count that the set-up no longer adds (listed in the PR body).
- File overlap: AIAD-381 (dependency), AIAD-383 (`test_connector_config.py`), AIAD-401 (`test_first_import.py`), AIAD-412 (`test_credentials.py`) and AIAD-434 (all of the above). Do not run this task in the same batch as AIAD-383, AIAD-401, AIAD-412 or AIAD-434. Merge `origin/development` before review.
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: fake keys and tokens only; no real tenant name, ID or secret.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The removal of the endpoint, its tests and its OpenAPI operation (AIAD-434).
- The 13 call sites that test the endpoint itself.

## Done when
- [ ] `backend/tests/admin/credentials_helper.py` has `seed_credentials`, with a test that a seeded credential decrypts with the test key and a seeded MOCO credential has its `baseUrl` in the connector config (REQ-002, REQ-070).
- [ ] Every set-up call that the build-time search finds (16 on `development` at 1880eaf6, about 23 with AIAD-381) uses the helper. `grep -rn -A1 "\.put(" backend/tests | grep -E "/credentials|CREDS"` lists only the calls that test the endpoint itself (13 on `development` at 1880eaf6); the PR body lists them. `DELETE .../credentials` calls do not count.
- [ ] Every importer of `admin.test_credentials` (eight on `development` at 1880eaf6, nine with AIAD-381) still imports without change in meaning.
- [ ] Tests carry `@pytest.mark.req(...)`, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-439 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
