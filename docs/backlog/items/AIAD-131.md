---
key: AIAD-131
type: task
title: Store source credentials encrypted and add the Admin credential and
  test-connection API
status: ready
parent: AIAD-14
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1280
---
## Goal
`PUT /api/admin/connectors/{source}/credentials` stores credentials AES-256-GCM encrypted with `CREDENTIALS_ENCRYPTION_KEY` in `app.connector_credential` for the active tenant only; `POST /api/admin/connectors/{source}/test` runs `test_connection()`; `GET /api/admin/connectors` never returns a secret.

Brief: [docs/tasks/AIAD-131.md](../../tasks/AIAD-131.md) · Requirements: REQ-002, REQ-070 · Sprint: 1 · Branch: `feat/AIAD-131-connector-credentials-api`

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/sync/credentials.py`
- `backend/migrations/versions/0009_connector_credential.py`
- `backend/tests/admin/test_credentials.py`

## Acceptance checks
- Given an Admin of tenant A saves credentials, when an Admin of tenant B lists connectors, then B sees none of A's (REQ-002).
- Given saved credentials, when any API returns the connector, then the secret value is absent (REQ-002, REQ-070).
- Given a failing test connection, when the result returns, then it shows a clear error without the secret.

## Dependencies
- AIAD-130
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
