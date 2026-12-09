# AIAD-438: Table widgets: use the server-side sort, filter and paging for large results

**Story:** AIAD-37 · **Requirement IDs:** REQ-025, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 3046)
**Risk:** risk:low — frontend only: no auth, payments, personal data rule, migration, infrastructure or production config. The query API (AIAD-437) decides which rows a user may get. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-192 (`DataTable`), AIAD-437 (the `table` parameters and `totalRows` of `POST /api/query`)
**Branch:** `feat/AIAD-438-table-server-mode` off `development` · **Approx. changed lines:** 250 (tests included) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, PR #327 review round 2): scope split out of AIAD-192 by the Orchestrator; the backend part is AIAD-437.

## Decisions before start
This task follows the decisions of AIAD-437 ("Decisions before start", points 1 to 4: what "large" means, where the parameters live, grouping in server mode, timing). Read them in the log of item AIAD-437 before you start. This brief assumes the recommended options; if the log says otherwise, stop and ask the Orchestrator.

## Rules of sort and filter
The server mode reuses the rule set of `backend/src/aiad/metrics/table_rules.py` (AIAD-193, shared function, PR #342): the browser sort of AIAD-436 and the server sort give one order.

## Goal
A table widget with a large result sorts, filters and pages through the query API. The user sees the same controls as for a small table, the global filters stay, and the browser never holds the full large result.

## Context
- State after AIAD-192 (PR #326; read the merged code, the line numbers can move):
  - `frontend/src/widgets/DataTable.tsx` sorts, filters (text, `includesString`), groups and pages (10 rows a page, `PAGE_SIZE`) in the browser with TanStack Table (`createSortedRowModel`, `createFilteredRowModel`, `createGroupedRowModel`, `createPaginatedRowModel`).
  - `frontend/src/features/dashboards/useDashboardQuery.ts` posts one batch for all widgets of a dashboard (`POST /api/query`) and keeps the previous data while a changed filter loads (`keepPreviousData`).
- After AIAD-437 a result has `totalRows`. When `totalRows` is larger than the number of rows in the result, the table is in server mode:
  - `DataTable` uses TanStack's manual mode (`manualPagination`, `manualSorting`, `manualFiltering`, `rowCount: totalRows`).
  - A new hook (for example `frontend/src/features/dashboards/useTablePage.ts`) posts one item to `POST /api/query` with the same `query` and global filters and a `table` object (`page`, `pageSize`, `sort`, `filter`), with TanStack Query and `keepPreviousData`. The key holds the widget, the global filters and the table state.
  - The filter text waits about 300 ms after the last key press before it sends a request.
  - A change of the global filters or of the sort or filter goes back to page 1.
  - Grouping: with decision 3 as recommended, the "Group by" control is disabled in server mode, and a short text says why.
  - Page text: "Page n of m" from `totalRows`.
- Files to change or add: `frontend/src/widgets/DataTable.tsx`, `frontend/src/widgets/DataTable.test.tsx`, the new hook and its test, `frontend/src/widgets/types.ts` (add `totalRows?: number` to `QueryResult`; only the widget spec types are generated, in `frontend/src/generated/widget-spec.ts`), `frontend/src/strings.ts`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-025`, `### REQ-076`. ADR-012 (TanStack Table for tables).

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/08-dashboard-templates-a-e.png` (table widgets) and `docs/design/boards/06-interaction-states.png` (loading and disabled states). Server mode looks the same as browser mode; a page change keeps the old rows until the new page loads (no empty flash). If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). All controls work with the keyboard; the page text is a polite live region (as in AIAD-192); the disabled "Group by" control has a text that says why; the focus stays on the control that the user used after the new page loads. axe in Chromium (AIAD-416).
- Small results keep the browser mode of AIAD-192 without a change.
- No new dependency. Copy in `frontend/src/strings.ts`, English, ASD-STE100.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- File overlap: AIAD-436 changes `DataTable.tsx` and `useDashboardQuery.ts`. Do not run this task in the same batch as AIAD-436.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The query API (AIAD-437) and server-side grouping.
- The CSV export (AIAD-436).

## Done when
- [ ] Given a table result with `totalRows` 1,500 and 1,000 rows, when I go to page 2, sort a column or type a filter, then the table sends one request with the `table` object and shows the page from the API (REQ-025).
- [ ] Given server mode and a changed global filter, then the table goes back to page 1 and the request holds the new global filters (REQ-025).
- [ ] Given a small result, then no extra request is sent and the browser mode of AIAD-192 works as before.
- [ ] Given only a keyboard, when I use the controls in server mode, then all work and the focus stays on the control (REQ-076).
- [ ] axe finds 0 serious or critical issues on the dashboard page (REQ-076).
- [ ] Tests carry `REQ-025` in the Vitest titles, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- DataTable useTablePage`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-438 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
