# AIAD-437: Add server-side sort, text filter and paging of large table results to the query API

**Story:** AIAD-37 · **Requirement IDs:** REQ-025, REQ-066 (REQ-024 only if decision 2 changes the widget spec) · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 3045)
**Risk:** risk:high — the task builds SQL from user input (a sort column and a filter text) on curated views that hold per-person rows (time entries, people), under RLS (OWASP A03 injection; the RLS rules of REQ-066 and the role guard of REQ-053 must hold). No migration and no new data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-192 (the table widget). Proposal for the Tech Lead: also AIAD-198 (see "Decisions before start", point 4).
**Branch:** `feat/AIAD-437-query-table-paging` off `development` · **Approx. changed lines:** 280 (tests included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, PR #327 review round 2): scope split out of AIAD-192 by the Orchestrator. AIAD-192 says "through the query API for large ones", but `WidgetQuery` has no sort, filter or paging parameters, so PR #326 sorts, filters and pages in the browser only. The frontend part is AIAD-438.

## Decisions before start (Tech Lead)
Do not start this task before the Tech Lead decides points 1 to 4. The Orchestrator records the decisions in the log of item AIAD-437, and the engineer follows the log where it differs from this brief.
1. **What "large" means.** No requirement or ADR defines it. Today `POST /api/query` has no row limit: it returns every row of a widget query. Proposal: a result is large when it has more than 1,000 rows. Without paging parameters, the API returns at most the first 1,000 rows and the total count; the table then switches to server mode (AIAD-438). Alternative: page every table on the server (simpler rule, one request per page change also for small tables).
2. **Where the parameters live.** Recommended: in the request item, next to `query` (`QueryItem.table`), not in `WidgetQuery`. `WidgetQuery` is the stored, versioned widget spec (ADR-012; `backend/src/aiad/dashboards/spec.py` feeds `docs/api/widget-spec.schema.json` and the frontend types), and a page number or a filter text is view state, not a spec value. Alternative: add them to the spec, which changes ADR-012 and `spec_version`.
3. **Grouping in server mode.** Recommended: not available for a large result; the table says why (AIAD-438). Server-side grouping is not in this task.
4. **Timing.** Today no table result is large: a table widget is a metric with at most one dimension (one row per person, project or client), and `compile_query` rejects datasets ("datasets are not supported yet", `backend/src/aiad/metrics/compiler.py`). Large results come with dataset widgets (AIAD-198, uploads up to 20 MB). Proposal: add AIAD-198 as a dependency, or put AIAD-437 and AIAD-438 below the sprint-3 cut line.

## Goal
`POST /api/query` can return one page of a table result: sorted by one result column, filtered by a text, with the total row count. A large result never goes to the browser in full.

## Context
- `backend/src/aiad/api/query.py`:
  - `QueryItem` (about line 51) has `widgetId` and `query`. Add an optional `table` model (with decision 2 as recommended): `page` (integer, from 1), `pageSize` (integer, 10 to 100), `sort` (optional: `column`, one of the result column names, and `direction`, `asc` or `desc`) and `filter` (optional string, at most 200 characters). `extra="forbid"` as the other models.
  - `run_queries` (about lines 78-136) executes `text(c.sql)` with `c.params` per item. For an item with `table`, or a result over the limit of decision 1, run the compiled SQL as a subquery: `SELECT *, count(*) OVER () AS total_rows FROM (<compiled sql>) AS r WHERE <filter> ORDER BY <column> <direction> LIMIT :limit OFFSET :offset`.
  - The sort column comes only from `c.columns` (the compiled result columns), never from the request text: an unknown column is 422. Quote the column name as an identifier.
  - The filter is a bound parameter: `CAST(<column> AS text) ILIKE :pattern` for each result column, joined with `OR`. Escape `%`, `_` and `\` in the filter text. The filter is case-insensitive "contains", as the browser filter of AIAD-192 (TanStack `includesString`).
  - The ETag (`_etag`, about line 67) hashes the whole batch, so the page, sort and filter are part of it. Keep it so; a test proves that two pages have two ETags.
  - Add `totalRows` (integer) to each result.
- `backend/src/aiad/metrics/compiler.py`: no change in `compile_query` unless the subquery needs the column names; `Compiled.columns` already lists them.
- `docs/api/openapi.yaml`: the `items` schema of `POST /api/query` (about lines 277-288) gets `table`; `QueryResult` (about line 2085) gets `totalRows`; the description says what "large" means (decision 1).
- Tests: `backend/tests/metrics/test_query_api.py` (integration, PostgreSQL 16) and `backend/tests/metrics/test_compiler.py`. Use synthetic rows: for example 1,500 synthetic people in `hours` by `person`.
- File overlap: AIAD-193 (export) and AIAD-194 (drill-down) also change `backend/src/aiad/api/query.py`. Do not run this task in the same batch as AIAD-193 or AIAD-194. If AIAD-193 has merged with the table filter and sort (its "Decision before start", option a), reuse its filter and sort function; if this task merges first, AIAD-193 reuses yours.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-012 (widget spec), ADR-003 (data store and multi-tenancy) and `docs/architecture.md` §3 (RLS). Requirement text: `docs/requirements.md`, `### REQ-025`, `### REQ-066` (and `### REQ-024` if decision 2 changes the spec).

## Constraints
- No SQL text from the request: the sort column is one of the compiled result columns, and the filter is a bound parameter (OWASP A03).
- RLS and the Management guard stay as they are; the subquery runs in the same tenant session.
- No change of `WidgetQuery`, `spec_version` or `docs/api/widget-spec.schema.json` (unless decision 2 says so; then stop and ask the Orchestrator, because the scope changes).
- The text form of a cell on the server (`CAST(... AS text)`) can differ from the browser's (`1.5000` against `1.5`). In server mode only the server filters, so this is consistent within one mode. Write it in the OpenAPI description.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, ID or secret.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The table UI in server mode (AIAD-438).
- Server-side grouping.
- The CSV export (AIAD-193) and the drill-down (AIAD-194).

## Done when
- [ ] Given a result of 1,500 rows and `table: {page: 2, pageSize: 50}`, then the API returns rows 51 to 100 and `totalRows: 1500` (REQ-025).
- [ ] Given a sort on a result column, then the rows come in that order; given a sort on a name that is not a result column, then the API returns 422 and runs no query (REQ-025, OWASP A03). The sort column is the only value that the API rejects.
- [ ] Given a filter text with SQL syntax (for example `'; DROP TABLE x; --`), then the API returns 200, treats the text as data (a bound parameter) and returns only the rows that contain it; no table changes. There is no keyword list: a filter `select` finds a cell "Select Ltd" (OWASP A03).
- [ ] Given a name with an apostrophe (for example `O'Brien`), then the filter finds it.
- [ ] Given a filter text with `%` or `_`, then it matches those characters literally, case-insensitive.
- [ ] Given no `table` and a result over the limit of decision 1, then the API returns at most the limit and the true `totalRows`.
- [ ] Given two tenants, then the paged result of tenant A holds no row of tenant B, and `totalRows` counts only tenant A's rows (REQ-066; the isolation suite still passes).
- [ ] Two pages of one widget have two ETags; a repeat of one page with `If-None-Match` gives 304.
- [ ] Tests carry `@pytest.mark.req("REQ-025")`, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_query_api.py tests/isolation` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-437 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
