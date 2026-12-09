---
key: AIAD-436
type: task
title: "Switch on Export CSV on dashboard table widgets: pass the global filters
  and test the download"
status: done
parent: AIAD-37
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3035
pr: "361"
---
## Goal
A Management user selects "Export CSV" on a table widget of a dashboard, and the browser saves a CSV file with the rows and columns of the widget and the current global filters (REQ-025, acceptance criterion 2), plus the table's own filter and sort (AIAD-193 decision: option (a)).

Split out of AIAD-192 by the Orchestrator on 2026-12-09 (PR #326): AIAD-192 builds the button and `downloadCsv` in `DataTable.tsx` and `WidgetRenderer.tsx`, but `frontend/src/routes/dashboards/$id.tsx` (about line 99) does not pass `globalFilters`, because `POST /api/query/export` does not exist until AIAD-193. So the button stays hidden.

Requirements: REQ-025 (acceptance criterion 2), REQ-076 · Risk: risk:low (frontend only; the export API decides the access) · Estimate: M (≈200 lines with an e2e test, ≈1.0M tokens) · Sprint: 3 (rank 3035, after AIAD-193) · Brief: [docs/tasks/AIAD-436.md](../../tasks/AIAD-436.md)

## Areas likely touched
- `frontend/src/features/dashboards/useDashboardQuery.ts` (export the `globalFilters` build), `frontend/src/routes/dashboards/$id.tsx` (pass the prop).
- `frontend/src/widgets/DataTable.tsx` (`downloadCsv`: link in the document, later revoke of the object URL, safe file name; the table filter and sort if the contract has them).
- `frontend/src/widgets/WidgetRenderer.test.tsx`, `frontend/src/widgets/DataTable.test.tsx`, `frontend/e2e/screens/aiad-436.spec.ts` (new).

## Acceptance checks
- Given a dashboard with a table widget and a client filter, when I select "Export CSV", then the browser saves `<title>.csv` and the request holds the widget query and the dashboard's global filters (REQ-025). Playwright, Chromium and Firefox.
- Given a table in the chat, then no "Export CSV" button shows.
- Given a failed export, then the error text shows and the button works again.
- REQUIRED: the export request sends `tableFilter` and `sort`.
- REQUIRED: `DataTable` sorts every column with one custom sort function that follows `backend/src/aiad/metrics/table_rules.py` (natural text, numbers, null last in both directions); a frontend test uses the same example rows and expected order as the backend test.

## Dependencies
- AIAD-192
- AIAD-193

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; split out of AIAD-192 by the Orchestrator (PR #326); estimate S -> M (about 200 lines with an e2e test)
- 2026-12-09 (orchestrator): Decision (PR #342 review round 1): the server owns one rule set for sort and filter, in backend/src/aiad/metrics/table_rules.py. REQUIRED here: the export request sends tableFilter and sort; DataTable.tsx sorts every column with one custom sort function (natural text, case-insensitive; numbers by value; null last in both directions); a frontend test uses the same example rows and expected order as the backend test. The Export CSV button stays hidden until this task.
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (frontend-engineer): PR #361
- 2026-12-09 (orchestrator): in_review -> done
