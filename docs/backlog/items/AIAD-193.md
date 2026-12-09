---
key: AIAD-193
type: task
title: Add server-side CSV export with formula escaping
status: done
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

Decision before start (Tech Lead, added 2026-12-09): does the export request carry the table's own text filter and sort, so that the file matches what the user sees (REQ-025, criterion 2)? The contract takes only `query` and `globalFilters` today. Recommended (Orchestrator): yes; then the task also changes `docs/api/openapi.yaml`, and the estimate goes from S to M. See "Decision before start" in the brief. Do not start before the decision is in this log.

## Areas likely touched
- `backend/src/aiad/api/query.py` (export route), `backend/src/aiad/metrics/csv_export.py`
- `backend/tests/metrics/test_csv_export.py`
- `docs/api/openapi.yaml` (only if the export request gets the table filter and sort)
- Do not batch with AIAD-194 or AIAD-437 (`api/query.py`).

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
- 2026-12-09 (planner): decision before start added to the brief: the export request carries the table filter and sort, or not (REQ-025 criterion 2); Tech Lead decides, Orchestrator recommends yes (PR #327 review round 2)
- 2026-12-09 (orchestrator): Decision before start: option (a), the export request carries tableFilter and sort (Orchestrator recommendation, taken under the Tech Lead's standing instruction of 2026-12-09)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review (PR #342)
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): The server owns the sort rules (table_rules.py); AIAD-436 and AIAD-438 got required frontend criteria so that the browser sort follows them, and the Export button stayed hidden until AIAD-436. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #342).
