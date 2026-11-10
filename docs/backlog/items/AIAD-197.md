---
key: AIAD-197
type: task
title: Propose and confirm the column mapping of an upload with never-store warnings
status: backlog
parent: AIAD-59
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: M
rank: 3070
---
## Goal
`GET /api/uploads/{id}/mapping-proposal` asks the small model for a name and type per column from the header and 20 sample rows (inside data blocks); `PUT /api/uploads/{id}/mapping` saves the user's mapping, lets the user drop columns, warns on never-store name patterns (IBAN, birthday, address, salary), loads `core.dataset_row` and deletes the original file.

Brief: [docs/tasks/AIAD-197.md](../../tasks/AIAD-197.md) · Requirements: REQ-047, REQ-069, REQ-077 · Sprint: 3 · Branch: `feat/AIAD-197-upload-column-mapping`

## Areas likely touched
- `backend/src/aiad/uploads/mapping.py`
- `backend/tests/uploads/test_mapping.py`

## Acceptance checks
- Given an upload, when the proposal is requested, then each column has a name and type (REQ-047).
- Given a column named "IBAN", when the proposal returns, then it carries a never-store warning (REQ-077).
- Given an upload without a confirmed mapping, when the query API or the AI looks for datasets, then it is not listed.

## Dependencies
- AIAD-196
- AIAD-144

## Log
- 2026-11-10 (planner): created
