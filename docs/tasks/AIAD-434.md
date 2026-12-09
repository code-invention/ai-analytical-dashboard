# AIAD-434: Remove the deprecated PUT /api/admin/connectors/{source}/credentials and move its tests to the connect API

**Story:** AIAD-360 · **Requirement IDs:** REQ-002, REQ-070, REQ-089 · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 2908.5)
**Risk:** risk:high — it removes a credential write path of the Admin API and rewrites the tests that prove the credential rules: encrypted storage, tenant scope, Admin only, no secret in a response, a column or the audit log (REQ-002, REQ-070). A lost assertion would hide a credential leak. No migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-381 (it changes `connectors.py`, `openapi.yaml` and the same test files; the removal was split out of it by the Orchestrator on 2026-12-09) and AIAD-439 (the test helper; it replaces the 16 set-up calls of the old endpoint)
**Branch:** `refactor/AIAD-434-remove-put-credentials` off `development` · **Approx. changed lines:** 300 (most of it in tests) · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning, on the Orchestrator's split of AIAD-381). Review round 2 of PR #327: the test helper is split out to AIAD-439, because the first scope (helper, 29 call sites, removal) was about 410 changed lines.

## Goal
The Admin API has one way to store source credentials: the connect API (`POST /api/admin/connectors/{source}/connect`, AIAD-370), which tests the access before it saves it. The deprecated `PUT /api/admin/connectors/{source}/credentials` is gone. Every credential rule that the old endpoint's tests proved is still proved.

## Context
- Why now: until this task merges, the old endpoint can store a credential for a source that "remove access" (AIAD-381) has paused, and it does not clear `paused`. The connect API clears `paused` (AIAD-381). The frontend does not call the old endpoint (check: `grep -rn "/credentials" frontend/src`).
- Call sites of the old endpoint in `backend/tests` on 2026-12-09: 29 in 7 files (search: `grep -rn "/credentials\|put(CREDS" backend/tests`). AIAD-439 replaces the 16 set-up calls in `test_credentials.py`, `test_connector_config.py`, `test_sync_overview.py`, `test_reconcile_confirm.py`, `test_first_import.py` and `test_sync_trigger.py` with `seed_credentials`. This task handles the other 13, which test the endpoint itself. Search again before you start: line numbers move after AIAD-381 and AIAD-439, and a set-up call that AIAD-439 missed is yours to replace with the helper.
- Files to change:
  - `backend/src/aiad/admin/connectors.py`: remove `put_credentials` (the `@router.put("/{source}/credentials")` route, about lines 126-175) and `CredentialsBody` if nothing else uses it. Keep `save_credentials`, `load_credentials` and the connect API. Keep `DELETE /{source}/credentials` of AIAD-381.
  - `docs/api/openapi.yaml`: remove the `put` operation of `/api/admin/connectors/{source}/credentials` (about line 883; keep the path if AIAD-381 added its `delete` there), and the mention "the credentials endpoint writes baseUrl" in the description of `PUT /api/admin/connectors/{source}` (about line 870): the connect API writes `baseUrl` now.
  - Tests of the old endpoint: move each assertion that still adds coverage to the connect API tests (`backend/tests/admin/test_connector_connect.py`), and delete the rest:
    - `backend/tests/admin/test_credentials.py` (10 calls at lines 161, 175, 191, 214, 228, 231, 242, 243, 364 and 370): `test_req002_only_admin_reaches_the_credential_routes`, `test_req002_tenant_b_admin_sees_none_of_tenant_a_credentials`, `test_req070_no_response_and_no_stored_column_holds_the_secret`, `test_req002_a_base_url_outside_the_allow_list_is_rejected_and_nothing_is_stored`, `test_req002_unknown_source_is_404_and_fixed_host_sources_ignore_the_base_url`, `test_req002_a_second_save_replaces_the_secret`, `test_req002_the_api_says_teamos_and_stores_notion`. Check each against `test_connector_connect.py` first; keep a rule that only the old tests prove.
    - `backend/tests/admin/test_connector_audit.py` (3 calls at lines 24, 26 and 67): `test_req002_first_access_is_saved_then_replaced_with_one_row_each` and `test_req070_no_column_of_an_audit_row_holds_the_secret` become tests of the connect API (actions `connector.access_saved` and `connector.access_replaced`), if `test_connector_connect.py` does not prove them yet (it checks the actions at about lines 58-79).
    - A new test: `PUT /api/admin/connectors/moco/credentials` answers 405 (or 404), and stores nothing.
  - Shared names: every importer of `admin.test_credentials` (eight on `development` at 1880eaf6, nine with AIAD-381, which adds `test_connector_manage.py`; search again: `grep -rln "from admin.test_credentials import" backend/tests`) uses them. On `development` at 1880eaf6 these are `test_connector_audit.py`, `test_connector_config.py`, `test_connector_connect.py`, `test_first_import.py`, `test_prebuilt_dashboards.py`, `test_reconcile_confirm.py`, `test_sync_overview.py` and `test_sync_trigger.py`. The names are `A`, `B`, `API_TOKEN`, `KEY`, `OK`, `BODY`, `CREDS`, `_app`, `_client`, `_stored`, `_Factory` and `_COOKIES`. They stay in `test_credentials.py`, or they move to `backend/tests/admin/credentials_helper.py` (AIAD-439) in the same PR that updates every importer. Delete `CREDS` and `BODY` only when no file imports them (`grep -rn "BODY\|CREDS" backend/tests/admin`). The crypto and key-format tests of `test_credentials.py` (lines 99-156 and 342-355) stay.
  - `test_connector_audit.py` is also an import source: `test_connector_manage.py` (AIAD-381, PR #328 (AIAD-381) at 7f27609c) imports `ALL_COLUMNS` and `_rows` from it. Keep both names in `test_connector_audit.py` with the same meaning when you rewrite its two tests, or update that importer in the same PR.
  - `test_connector_manage.py` also has `DELETE .../credentials` calls (4 at 7f27609c). They test AIAD-381 and stay.
  - `docs/runbook.md`: the section "Source credentials (AIAD-270)" (line 20) and the table row at about line 173 ("Store it (see "Source credentials")") name no endpoint today. Say that an Admin stores the access on the Data sources page (connect dialog); keep the header formats.
- Size: about 55 lines in `connectors.py`, 30 in `openapi.yaml`, 120 deleted and 80 added in the tests, 15 for the 405 test, 6 in the runbook: about 300, under 400. AIAD-381 adds no endpoint test of the old `PUT` (its 7 calls are set-up, for AIAD-439), so it does not change this estimate. The call counts are snapshots on `development` at 1880eaf6: search again at build time.
- File overlap: AIAD-381 (dependency, in flight) and AIAD-401 change `connectors.py` and `openapi.yaml`; AIAD-401 also changes `test_first_import.py`; AIAD-412 changes `test_credentials.py` and `test_connector_connect.py`. Do not run this task in the same batch as AIAD-401, AIAD-412 or AIAD-439. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-009 (credential storage), ADR-008. Requirement text: `docs/requirements.md`, `### REQ-002`, `### REQ-070`, `### REQ-089`.

## Constraints
- No change in how credentials are encrypted or stored; no migration.
- No production code path stores credentials without the access test.
- Count the assertions before and after: the PR body lists each removed test and the test that proves its rule now, or "no longer needed: <reason>".
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: fake keys and tokens only; no real tenant name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If the diff passes 400 lines, stop and ask the Orchestrator.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The test helper and the 16 set-up calls (AIAD-439).
- The Manage API (AIAD-381) and the Manage panel (AIAD-382).
- OAuth (AIAD-384).

## Done when
- [ ] `PUT /api/admin/connectors/{source}/credentials` answers 405 (or 404) and stores nothing; `docs/api/openapi.yaml` has no such operation (REQ-002).
- [ ] Every credential rule that the old tests proved is proved by a connect API test or by the helper-based tests: Admin only, tenant scope, no secret in a response, a column or an audit row, the base URL allow-list, the replace of a second save, the TeamOS-to-Notion name (REQ-002, REQ-070). The PR body has the list.
- [ ] No test calls the old endpoint: `grep -rn -A1 "\.put(" backend/tests | grep -E "/credentials|CREDS"` shows only the 405 test. The `DELETE .../credentials` calls of AIAD-381 are not `PUT` calls and stay.
- [ ] Every importer of `admin.test_credentials` (eight on `development` at 1880eaf6, nine with AIAD-381) and of `admin.test_connector_audit` still imports.
- [ ] `docs/runbook.md` says how an Admin stores the access.
- [ ] Tests carry `@pytest.mark.req(...)`, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin tests/isolation` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-434 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
