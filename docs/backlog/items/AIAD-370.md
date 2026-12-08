---
key: AIAD-370
type: task
title: "Add the connect API: test the unsaved access and save it only after a pass"
status: done
parent: AIAD-366
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 318
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/286
---
## Goal
`POST /api/admin/connectors/{source}/connect` checks the form of the access, tests the unsaved access in memory and stores it (encrypted) only after the test passes. A call on a connected source replaces the access only after a pass.

Brief: [docs/tasks/AIAD-370.md](../../tasks/AIAD-370.md) · Requirements: REQ-089, REQ-090, REQ-002, REQ-068, REQ-070 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 318) · Branch: `feat/AIAD-370-connector-connect-api` · Approx. lines: 320 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/sync/http.py`
- `backend/src/aiad/admin/audit.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given a failing test, when the Admin calls connect, then no `app.connector_credential` row, no config change and no audit row exist (REQ-089).
- Given a passing test, then the credential row exists (encrypted), the config has the `baseUrl`, and one `connector.access_saved` row exists (REQ-089, REQ-002).
- Given stored access and a failing new access, then the old access stays and works; given a passing new access, then it replaces the old one and the audit row says `connector.access_replaced` (REQ-089).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_connect.py`

## Dependencies
- AIAD-367
- AIAD-368

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
