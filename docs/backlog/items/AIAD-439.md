---
key: AIAD-439
type: task
title: Seed test credentials with a helper instead of the deprecated PUT
  credentials endpoint (tests only)
status: backlog
parent: AIAD-360
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: S
rank: 2908.4
---
## Goal
The backend tests that only need stored credentials as a set-up store them with one test helper, `seed_credentials` in `backend/tests/admin/credentials_helper.py`. They do not call the deprecated `PUT /api/admin/connectors/{source}/credentials`. No test changes what it proves.

Split out of AIAD-434 on 2026-12-09 (PR #327 review round 2): `backend/tests` has 29 calls of the old endpoint in 7 files, and the full removal was about 410 changed lines. This task replaces the 16 set-up calls. AIAD-434 removes the endpoint and the 13 calls that test it.

Requirements: REQ-002, REQ-070 · Risk: risk:medium (tests only; no production code, API or migration change; the changed tests prove the credential rules) · Estimate: S (≈120 lines, ≈0.5M tokens) · Sprint: 3 (rank 2908.4, before AIAD-434) · Brief: `docs/tasks/AIAD-439.md`

## Areas likely touched
- `backend/tests/admin/credentials_helper.py` (new): `seed_credentials`.
- Set-up calls: `backend/tests/admin/test_credentials.py` (5), `test_connector_config.py` (6), `test_sync_overview.py` (2, lines 87 and 214), `test_reconcile_confirm.py` (1, line 86), `test_first_import.py` (1, line 60), `test_sync_trigger.py` (1, line 12).
- The shared names that eight test files import from `admin.test_credentials` stay there with the same meaning.
- Do not batch with AIAD-383 (`test_connector_config.py`), AIAD-401 (`test_first_import.py`), AIAD-412 (`test_credentials.py`) or AIAD-434.

## Acceptance checks
- Given a credential seeded with the helper, then it decrypts with the test key, and a MOCO credential has its `baseUrl` in the connector config (REQ-002, REQ-070).
- No set-up call of the old endpoint is left: `grep -rn "put(CREDS\|/credentials\"" backend/tests` shows only the 13 endpoint calls and the line that defines `CREDS`.
- The assertion count of each changed test is unchanged (an audit-row count that the set-up no longer adds is listed in the PR body).
- End-to-end check: `cd backend && uv run pytest -q tests/admin` with `AIAD_TEST_DATABASE_URL` set.

## Dependencies
- AIAD-381

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-434 (PR #327 review round 2)
