# AIAD-436: Switch on Export CSV on dashboard table widgets: pass the global filters and test the download

**Story:** AIAD-37 · **Requirement IDs:** REQ-025 (acceptance criterion 2), REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 3035)
**Risk:** risk:low — the frontend only shows a button and saves a file that the export API returns. The export API (AIAD-193, risk:high) decides which rows and columns a user may get (REQ-053, RLS); this task changes no access rule, no stored data and no API. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-192 (PR #326: `DataTable`, the hidden "Export CSV" button and `downloadCsv`), AIAD-193 (`POST /api/query/export`)
**Branch:** `feat/AIAD-436-table-export-csv` off `development` · **Approx. changed lines:** 200 (tests included) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, PR #327 review round 2): scope split out of AIAD-192 by the Orchestrator, because the export API does not exist until AIAD-193.

## Goal
A Management user selects "Export CSV" on a table widget of a dashboard, and the browser saves a CSV file. The file holds the rows and columns of the widget with the current global filters of the dashboard (REQ-025, acceptance criterion 2), and with the table's own filter and sort (AIAD-193 decision: option (a), the export API takes them).

## Context
- State after AIAD-192 (PR #326; read the merged code, the line numbers can move):
  - `frontend/src/widgets/DataTable.tsx` has `ExportRequest { query; globalFilters }`, `downloadCsv(request, name)` (it posts to `/api/query/export`, makes an object URL, clicks a link and revokes the URL with `setTimeout(..., 0)`) and the "Export CSV" button. The button shows only when the `exportRequest` prop is set.
  - `frontend/src/widgets/WidgetRenderer.tsx` has a `globalFilters?: unknown` prop. It sets `exportRequest = { query: spec.query, globalFilters }` on `DataTable` when `globalFilters` is set.
  - `frontend/src/routes/dashboards/$id.tsx` (about line 99) does not pass `globalFilters` to `WidgetRenderer`; a comment there says that the button goes live after AIAD-193.
  - `frontend/src/features/dashboards/useDashboardQuery.ts` builds the `globalFilters` body (`dateFrom`, `dateTo`, `clientIds`; empty fields left out) inside `queryFn`. The export must send the same object.
- Files to change:
  - `frontend/src/features/dashboards/useDashboardQuery.ts`: move the `globalFilters` build into an exported function (for example `toGlobalFilters(filters: DashboardFilters)`), and use it in `queryFn`.
  - `frontend/src/routes/dashboards/$id.tsx`: pass `globalFilters={toGlobalFilters(filters)}` to `WidgetRenderer`, and remove the AIAD-193 comment. An empty object (no filters) still shows the button.
  - `frontend/src/widgets/DataTable.tsx`, `downloadCsv`, the object-URL handling:
    - Append the link to `document.body` before `click()` and remove it after; Firefox does not start a download from a link outside the document in all versions.
    - Revoke the object URL later than 0 ms (for example after 1 second), so that the browser has read the file. The Firefox e2e run proves it.
    - The file name comes from the widget title. Replace each character that is not a letter, a digit, a space, `-` or `_` with `-`, and use `export` when the result is empty.
  - The request body: send exactly what `docs/api/openapi.yaml` defines for `POST /api/query/export`. REQUIRED: `DataTable` adds its current filter (`filter` state, as `tableFilter`) and sort (`table.state.sorting`, as `sort` with `column` and `direction`) to the request.
  - REQUIRED: one custom sort function sorts every column of `DataTable` and follows the rule set of `backend/src/aiad/metrics/table_rules.py` (the source of the rules; read its docstring): numbers by value, text in natural order and case-insensitive, null last in both directions, a boolean as the text "false" or "true". A frontend test uses the same example rows and expected order as `backend/tests/metrics/test_csv_export.py`, so that the screen and the file have one order (Orchestrator decision, PR #342 review round 1).
  - Tests:
    - `frontend/src/widgets/WidgetRenderer.test.tsx`: a table widget with `globalFilters` shows "Export CSV"; without `globalFilters` (the chat) it does not.
    - `frontend/src/widgets/DataTable.test.tsx`: the request body has the query, the global filters (and the table filter and sort, if the contract has them); a failed export shows the error alert; the file name rule.
    - `frontend/e2e/screens/aiad-436.spec.ts` (or `frontend/e2e/grid.spec.ts`): mock `/api/me`, the dashboard, `/api/query` and `/api/query/export` with `page.route`, as `frontend/e2e/grid.spec.ts` does. Select "Export CSV", wait for the `download` event, and check the file name, the CSV text and the request body (with a global filter set). Chromium and Firefox.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-025`, `### REQ-076`. ADR-012 (widget spec and the server-side CSV export).

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/08-dashboard-templates-a-e.png` (table widgets) and `docs/design/boards/05-components.png` to `05-components-3.png` (buttons, alert). The button keeps the style of AIAD-192 (secondary, medium, loading state). If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). The button works with the keyboard and has a visible focus; the loading state keeps its accessible name; the error is a `role="alert"` text. axe in Chromium (AIAD-416).
- The chat does not show the button: only hosts that own global filters pass `globalFilters`.
- No new dependency. Copy in `frontend/src/strings.ts`, English, ASD-STE100.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, the mocked CSV, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The export API, its formula escaping and its access rules (AIAD-193).
- Server-side sort, filter and paging of large results (AIAD-437, AIAD-438).
- Export in the chat.

## Done when
- [ ] Given a dashboard with a table widget and a client filter, when I select "Export CSV", then the browser saves `<title>.csv`, and the request holds the widget query and the same global filters as the dashboard query (REQ-025). Playwright, Chromium and Firefox.
- [ ] Given a table in the chat (no `globalFilters`), then no "Export CSV" button shows.
- [ ] Given a failed export (HTTP 500), then the table shows the error text and the button works again.
- [ ] REQUIRED: given a table filter and a sort, then the export request holds `tableFilter` and `sort` (a `DataTable` test).
- [ ] REQUIRED: `DataTable` sorts every column with one custom sort function that follows `backend/src/aiad/metrics/table_rules.py` (natural text, numbers, null last in both directions); a Vitest test uses the same example rows and expected order as the backend test (REQ-025).
- [ ] axe finds 0 serious or critical issues on the dashboard page (REQ-076).
- [ ] Tests carry `REQ-025` in the Vitest and Playwright titles, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/screens/aiad-436.spec.ts` (or the file you used).
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-436 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
