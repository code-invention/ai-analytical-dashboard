---
key: AIAD-434
type: task
title: Remove the deprecated PUT /api/admin/connectors/{source}/credentials and
  seed test credentials with a helper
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
The Admin API has one way to store source credentials: the connect API (AIAD-370), which tests the access before it saves it. The deprecated `PUT /api/admin/connectors/{source}/credentials` is gone, and the tests seed credentials with a helper that calls `save_credentials`.

Until this task merges, the old endpoint can store a credential for a source that "remove access" (AIAD-381) has paused, and it does not clear `paused`.

Split out of AIAD-381 by the Orchestrator on 2026-12-09: the removal pushed that PR well past 400 lines (about 19 test call sites use the endpoint as set-up). AIAD-381 keeps the endpoint unchanged.

Requirements: REQ-002, REQ-070, REQ-089 · Risk: risk:high (it removes a credential write path and rewrites the tests that prove the credential rules: Admin only, tenant scope, no secret in a response, a column or the audit log; no migration) · Estimate: M (≈320 lines, ≈1.3M tokens) · Sprint: 3 (rank 2908.5, right after the Data sources part) · Brief: `docs/tasks/AIAD-434.md`

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`: remove `put_credentials` and `CredentialsBody`.
- `docs/api/openapi.yaml`: remove the `put` operation of `/api/admin/connectors/{source}/credentials` (about line 883) and the mention in the `PUT /{source}` description (about line 870).
- `backend/tests/admin/conftest.py` or `backend/tests/admin/credentials_helper.py` (new): the `seed_credentials` helper.
- `backend/tests/admin/test_credentials.py`, `test_connector_config.py`, `test_connector_audit.py`, `test_reconcile_confirm.py`, `test_connector_connect.py`.
- `docs/runbook.md` ("Source credentials" and the table row about line 173).

## Acceptance checks
- Given `PUT /api/admin/connectors/moco/credentials`, then the answer is 405 (or 404) and nothing is stored (REQ-002).
- Given the old tests of the endpoint, then each credential rule they proved is proved by a connect API test or a helper-based test; the PR body lists them (REQ-002, REQ-070).
- No test calls the old endpoint.
- End-to-end check: `cd backend && uv run pytest -q tests/admin tests/isolation` with `AIAD_TEST_DATABASE_URL` set.

## Dependencies
- AIAD-381

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-381 by the Orchestrator (2026-12-09)
