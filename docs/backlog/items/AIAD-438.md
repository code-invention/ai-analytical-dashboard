---
key: AIAD-438
type: task
title: "Table widgets: use the server-side sort, filter and paging for large results"
status: done
parent: AIAD-37
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3046
pr: "397"
---
## Goal
A table widget with a large result sorts, filters and pages through the query API (AIAD-437). The user sees the same controls as for a small table, and the global filters stay.

Split out of AIAD-192 by the Orchestrator on 2026-12-09 (PR #326). It follows the decisions of AIAD-437 (what "large" means, where the parameters live, no grouping in server mode, timing).

Requirements: REQ-025, REQ-076 · Risk: risk:low (frontend only) · Estimate: M (≈250 lines, ≈1.0M tokens) · Sprint: 3 (rank 3046) · Brief: [docs/tasks/AIAD-438.md](../../tasks/AIAD-438.md)

Note (2026-12-09, orchestrator): the server mode reuses the sort and filter rules of `backend/src/aiad/metrics/table_rules.py` (AIAD-193, PR #342).

## Areas likely touched
- `frontend/src/widgets/DataTable.tsx` (TanStack manual mode when `totalRows` is larger than the rows), `DataTable.test.tsx`, `frontend/src/widgets/types.ts`, `frontend/src/strings.ts`.
- A new hook, for example `frontend/src/features/dashboards/useTablePage.ts`, and its test.
- Do not batch with AIAD-436 (`DataTable.tsx`, `useDashboardQuery.ts`).

## Acceptance checks
- Given a large result, when I page, sort or filter, then the table sends one request with the `table` object and shows the page from the API (REQ-025).
- Given a changed global filter in server mode, then the table goes back to page 1 with the new filters.
- Given a small result, then the browser mode of AIAD-192 works as before.
- Given only a keyboard, then all controls work in server mode (REQ-076).

## Dependencies
- AIAD-192
- AIAD-437

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-192 by the Orchestrator (PR #326); follows the AIAD-437 decisions
- 2026-12-09 (orchestrator): Note: the server mode reuses the sort and filter rules of backend/src/aiad/metrics/table_rules.py (AIAD-193, PR #342).
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-09 (planner): From the PR #376 review (finding 3, info): without paging parameters the API returns at most 1,000 rows with truncated: true and totalRows; until this task lands, useDashboardQuery ignores both, so rows after the first 1,000 are dropped without notice. This task also shows that state. The CSV export does not use the server order yet (PR #376 decision).
- 2026-12-10 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): Design compared (Tech Lead rule 2026-12-10): Artifact 920e08f9 files project/States.dc.html (disabled input: bg-subtle, text-disabled, border-subtle, not-allowed; loading shows aria-busy), project/Dashboards.dc.html (table widget: header, row height, mono numbers, pager), project/Components.dc.html (read; saved locally, table and pager already match the existing components). Server mode uses the same controls as browser mode; only the disabled Group by select follows the States disabled input.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (frontend-engineer): Design files compared (Artifact 920e08f9-fe34-4451-9daf-0bf1f21bceb7): project/States.dc.html (disabled input, error alert, loading), project/Dashboards.dc.html (table widget), project/Components.dc.html (table 38px header, 44px rows, numbered pager). Difference kept on purpose: the widget table has 44px header rows and a Previous/Next pager from AIAD-192; the pager and row sizes are out of scope for AIAD-438. Error state uses the existing ErrorState component (matches the States error alert).
- 2026-12-10 (orchestrator): Bot review APPROVE on 59bb27b1 (PR #397, review 2). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) the decisions of AIAD-437 (large = more than 1,000 rows; table parameters in the request item; no grouping in server mode); (2) one PR of about 626 changed lines (about 260 are re-indentation inside the error branch). After the Tech Lead decision of 2026-12-10 the design was checked against the design Artifact (States, Dashboards, Components). Tech Lead check line: in server mode the screen order and filter matching can differ from the CSV export (AIAD-436 follow-up).
- 2026-12-10 (orchestrator): in_review -> done
