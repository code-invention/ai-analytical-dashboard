---
key: AIAD-434
type: task
title: Remove the deprecated PUT /api/admin/connectors/{source}/credentials and
  move its tests to the connect API
status: backlog
parent: AIAD-360
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2908.5
---
## Goal
The Admin API has one way to store source credentials: the connect API (AIAD-370), which tests the access before it saves it. The deprecated `PUT /api/admin/connectors/{source}/credentials` is gone. Every credential rule that the old endpoint's tests proved is still proved.

Until this task merges, the old endpoint can store a credential for a source that "remove access" (AIAD-381) has paused, and it does not clear `paused`.

Split out of AIAD-381 by the Orchestrator on 2026-12-09: the removal pushed that PR well past 400 lines. AIAD-381 keeps the endpoint unchanged. Split again on 2026-12-09 (PR #327 review round 2): `backend/tests` has 29 calls of the old endpoint in 7 files, and the full scope was about 410 changed lines. AIAD-439 adds the test helper and replaces the 16 set-up calls. This task removes the endpoint and handles the 13 calls that test the endpoint itself.

Requirements: REQ-002, REQ-070, REQ-089 · Risk: risk:high (it removes a credential write path and rewrites the tests that prove the credential rules: Admin only, tenant scope, no secret in a response, a column or the audit log; no migration) · Estimate: M (≈300 lines, ≈1.3M tokens) · Sprint: 3 (rank 2908.5, right after the Data sources part and AIAD-439) · Brief: `docs/tasks/AIAD-434.md`

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`: remove `put_credentials` and `CredentialsBody`.
- `docs/api/openapi.yaml`: remove the `put` operation of `/api/admin/connectors/{source}/credentials` (about line 883) and the mention in the `PUT /{source}` description (about line 870).
- `backend/tests/admin/test_credentials.py` (10 calls of the endpoint tests), `backend/tests/admin/test_connector_audit.py` (3 calls), `backend/tests/admin/test_connector_connect.py` (moved assertions and the 405 test).
- The shared names that eight test files import from `admin.test_credentials` (`A`, `B`, `API_TOKEN`, `KEY`, `OK`, `BODY`, `CREDS`, `_app`, `_client`, `_stored`, `_Factory`, `_COOKIES`) stay in `test_credentials.py`, or move to `backend/tests/admin/credentials_helper.py` in the same PR that updates every importer.
- `docs/runbook.md` ("Source credentials" and the table row about line 173).
- Do not batch with AIAD-401 (`connectors.py`, `openapi.yaml`, `test_first_import.py`), AIAD-412 (`test_credentials.py`, `test_connector_connect.py`) or AIAD-439.

## Acceptance checks
- Given `PUT /api/admin/connectors/moco/credentials`, then the answer is 405 (or 404) and nothing is stored (REQ-002).
- Given the old tests of the endpoint, then each credential rule they proved is proved by a connect API test or a helper-based test; the PR body lists them (REQ-002, REQ-070).
- No test calls the old endpoint, and the eight importers of `admin.test_credentials` still import.
- End-to-end check: `cd backend && uv run pytest -q tests/admin tests/isolation` with `AIAD_TEST_DATABASE_URL` set.

## Dependencies
- AIAD-381
- AIAD-439

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-381 by the Orchestrator (2026-12-09)
- 2026-12-09 (planner): split again (PR #327 review round 2): 29 test calls of the old endpoint in 7 files, about 410 lines; the helper and the 16 set-up calls moved to AIAD-439, which this task now depends on; title changed
