---
key: AIAD-197
type: task
title: Propose and confirm the column mapping of an upload with never-store warnings
status: in_review
parent: AIAD-59
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3070
pr: "380"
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
- Given a never-store column name, when the proposal is requested, then the model call has no sample value of that column (REQ-077).
- Given a changed and confirmed mapping, when it is saved, then AIAD returns the changed mapping (REQ-047).
- Given dropped columns, when the rows load, then no value of a dropped column is stored.
- Given a confirmed mapping, when the load completes, then the original file is deleted (OQ-33; the 7-day cleanup of unconfirmed uploads is AIAD-196).

## Dependencies
- AIAD-196
- AIAD-144

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high; masking, confirm/save, dropped-column and file-deletion checks added (AIAD-230, PR #6 review finding 1)
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): (1) the task gets migration 0051, which the brief did not name; (2) one PR above the 400-line target; (3) the mapping proposal checks the AI cost cap before the model call; when the cap is reached it returns the default mapping with a note.
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): a number column is stored as a double-precision value (about 15 significant digits); an integer stays exact inside the signed 64-bit range. Reason: the widgets read the values as JavaScript numbers, so more digits give no benefit.
