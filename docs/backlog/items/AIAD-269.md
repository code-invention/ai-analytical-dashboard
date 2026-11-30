---
key: AIAD-269
type: task
title: Remove stored records of switched-off MOCO areas in the nightly
  reconciliation (OQ-47b)
status: backlog
parent: AIAD-264
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 2045
---
## Goal
The nightly reconciliation removes the stored records of a MOCO area that is off for a tenant from `raw`, `core` and `curated` (OQ-47b proposed default); time entries keep their ID-and-name project and task rows.

Brief: [docs/tasks/AIAD-269.md](../../tasks/AIAD-269.md) · Requirements: REQ-086, REQ-009, REQ-077 · Sprint: 2 · Branch: `feat/AIAD-269-purge-off-moco-areas`

## Areas likely touched
- the AIAD-154 reconciliation module in `backend/src/aiad/sync/`
- `backend/tests/connectors/moco/test_purge_off_areas.py`

## Acceptance checks
- Given invoices off for tenant A, when reconciliation runs, then tenant A has no MOCO invoice and tenant B keeps its own (REQ-086).

## Dependencies
- AIAD-266
- AIAD-154

## Log
- 2026-11-30 (planner): created
