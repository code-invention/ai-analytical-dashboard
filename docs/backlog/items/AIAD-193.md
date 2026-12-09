---
key: AIAD-193
type: task
title: Add server-side CSV export with formula escaping
status: ready
parent: AIAD-37
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3030
---
## Goal
`POST /api/query/export` returns CSV of exactly the rows and columns the user may see with the current filters; values starting with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'`.

Brief: [docs/tasks/AIAD-193.md](../../tasks/AIAD-193.md) · Requirements: REQ-025, REQ-053 · Sprint: 3 · Branch: `feat/AIAD-193-csv-export-formula-escape`

## Areas likely touched
- `backend/src/aiad/api/query.py` (export route), `backend/src/aiad/metrics/csv_export.py`
- `backend/tests/metrics/test_csv_export.py`

## Acceptance checks
- Given a cell `=HYPERLINK(...)`, when exported, then the CSV holds `'=HYPERLINK(...)` (REQ-025).
- Given an Admin-only user, when exporting, then AIAD returns 403 (REQ-053).

## Dependencies
- AIAD-147

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high: personal data (AIAD-230, PR #6 review)
- 2026-12-09 (planner): brief approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
