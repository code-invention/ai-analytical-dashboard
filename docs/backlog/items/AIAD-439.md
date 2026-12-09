---
key: AIAD-439
type: task
title: Seed test credentials with a helper instead of the deprecated PUT
  credentials endpoint (tests only)
status: done
parent: AIAD-360
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: S
rank: 2908.4
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/337
---
## Goal
The backend tests that only need stored credentials as a set-up store them with one test helper, `seed_credentials` in `backend/tests/admin/credentials_helper.py`. They do not call the deprecated `PUT /api/admin/connectors/{source}/credentials`. No test changes what it proves.

Split out of AIAD-434 on 2026-12-09 (PR #327 review round 2): on `development` at 1880eaf6, `backend/tests` has 29 calls of the old endpoint in 7 files, and the full removal was about 410 changed lines. This task replaces the set-up calls (16 on `development` at 1880eaf6, about 23 with the new `test_connector_manage.py` of PR #328 (AIAD-381) at 7f27609c). AIAD-434 removes the endpoint and the calls that test it (13 on `development` at 1880eaf6). The counts are snapshots: search again at build time.

Requirements: REQ-002, REQ-070 · Risk: risk:medium (tests only; no production code, API or migration change; the changed tests prove the credential rules) · Estimate: S (≈140 lines, ≈0.5M tokens) · Sprint: 3 (rank 2908.4, before AIAD-434) · Brief: `docs/tasks/AIAD-439.md`

## Areas likely touched
- `backend/tests/admin/credentials_helper.py` (new): `seed_credentials`.
- Set-up calls on `development` at 1880eaf6: `backend/tests/admin/test_credentials.py` (5), `test_connector_config.py` (6), `test_sync_overview.py` (2), `test_reconcile_confirm.py` (1), `test_first_import.py` (1), `test_sync_trigger.py` (1). With AIAD-381: `test_connector_manage.py` (7 at 7f27609c). Search again at build time.
- The shared names stay in `admin.test_credentials` with the same meaning for every importer (eight on `development` at 1880eaf6, nine with AIAD-381).
- Do not batch with AIAD-383 (`test_connector_config.py`), AIAD-401 (`test_first_import.py`), AIAD-412 (`test_credentials.py`) or AIAD-434.

## Acceptance checks
- Given a credential seeded with the helper, then it decrypts with the test key, and a MOCO credential has its `baseUrl` in the connector config (REQ-002, REQ-070).
- No set-up call of the old endpoint is left: `grep -rn -A1 "\.put(" backend/tests | grep -E "/credentials|CREDS"` lists only the calls that test the endpoint itself (13 on `development` at 1880eaf6). `DELETE .../credentials` calls do not count.
- The assertion count of each changed test is unchanged (an audit-row count that the set-up no longer adds is listed in the PR body).
- End-to-end check: `cd backend && uv run pytest -q tests/admin` with `AIAD_TEST_DATABASE_URL` set.

## Dependencies
- AIAD-381

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-434 (PR #327 review round 2)
- 2026-12-09 (planner): PR #327 review round 3: counts given with their base (development 1880eaf6) and the AIAD-381 tests (PR #328 at 7f27609c: 7 more set-up calls in test_connector_manage.py, in scope; DELETE calls out of the check); about 140 lines, still S
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09: ready -> in_progress
- 2026-12-09: in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
