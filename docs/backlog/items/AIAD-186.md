---
key: AIAD-186
type: task
title: Add the never-store scan after a full synthetic sync and the PII
  inventory check
status: done
parent: AIAD-89
labels:
  - qa
  - risk:medium
  - sprint-2
estimate: M
rank: 2360
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/157
---
## Goal
A test runs a full synthetic sync of all four connectors with payloads that contain every never-store field (IBAN, credit number, home address, birthday, absence type, salary, worklogs, TAL data, excluded pages, HubSpot contact details) and then scans `raw`, `core`, the index and the captured logs; a second test compares personal columns in the schema with the PII inventory in architecture §9.

Brief: [docs/tasks/AIAD-186.md](../../tasks/AIAD-186.md) · Requirements: REQ-077, REQ-003, REQ-004, REQ-005, REQ-006, REQ-070 · Sprint: 2 · Branch: `test/AIAD-186-never-store-scan`

## Areas likely touched
- `backend/tests/compliance/test_never_store.py`, `test_pii_inventory.py`
- `backend/tests/compliance/pii_columns.yaml` (columns tagged personal; reviewer keeps it in sync with architecture §9)

## Acceptance checks
- Given the full synthetic sync, when the scan runs, then it finds 0 never-store values (REQ-077).
- Given a new personal column not in the YAML list, when the inventory test runs, then it fails.
- Given the captured logs of the sync and one chat, when searched for credential values, then none is found (REQ-070).

## Dependencies
- AIAD-276
- AIAD-133
- AIAD-134
- AIAD-136
- AIAD-153
- AIAD-145
- AIAD-121
- AIAD-266

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-186.md.
- 2026-12-01 (planner): added dependency AIAD-276 (follow-up from the AIAD-270 reviews)
- 2026-12-02: backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
