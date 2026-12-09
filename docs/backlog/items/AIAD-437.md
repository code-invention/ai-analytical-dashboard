---
key: AIAD-437
type: task
title: Add server-side sort, text filter and paging of large table results to
  the query API
status: done
parent: AIAD-37
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3045
pr: "376"
---
## Goal
`POST /api/query` can return one page of a table result: sorted by one result column, filtered by a text, with the total row count. A large result never goes to the browser in full.

Split out of AIAD-192 by the Orchestrator on 2026-12-09 (PR #326): `WidgetQuery` has no sort, filter or paging parameters, so AIAD-192 does these in the browser only. This item is the API part; AIAD-438 is the table part.

Decisions before start (Tech Lead; details in the brief): (1) what "large" means: no requirement defines it; proposal: more than 1,000 rows; (2) the parameters live in the request item, not in the stored widget spec (recommended); (3) no grouping in server mode (recommended); (4) timing: today no table result is large (metric widgets with one dimension; datasets come with AIAD-198), so the proposal is to add AIAD-198 as a dependency or to put AIAD-437 and AIAD-438 below the cut line. Do not start before the decisions are in this log.

Requirements: REQ-025, REQ-066 (REQ-024 only if decision 2 changes the widget spec) · Risk: risk:high (SQL built from a user's sort column and filter text on views with per-person rows, under RLS; OWASP A03) · Estimate: M (≈280 lines, ≈1.3M tokens) · Sprint: 3 (rank 3045) · Brief: [docs/tasks/AIAD-437.md](../../tasks/AIAD-437.md)

## Areas likely touched
- `backend/src/aiad/api/query.py` (`QueryItem.table`, the paged subquery, `totalRows`), `docs/api/openapi.yaml` (`POST /api/query` items and `QueryResult`).
- `backend/tests/metrics/test_query_api.py`, `backend/tests/metrics/test_compiler.py`.
- Do not batch with AIAD-193 or AIAD-194 (`api/query.py`).

## Acceptance checks
- Given 1,500 result rows and page 2 of 50, then the API returns rows 51 to 100 and `totalRows` 1500 (REQ-025).
- Given a sort on a name that is not a result column, then 422 and no query runs (OWASP A03).
- Given a filter text with SQL syntax (for example `'; DROP TABLE x; --`) or an apostrophe (`O'Brien`), then the API matches it literally as data: no 422, no keyword list, no table change (OWASP A03).
- Given two tenants, then a page of tenant A holds no row of tenant B, and `totalRows` counts only tenant A's rows (REQ-066).

## Dependencies
- AIAD-192

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added with four decisions before start (large, parameter place, grouping, timing); split out of AIAD-192 by the Orchestrator (PR #326)
- 2026-12-09 (planner): PR #327 review round 3: 422 only for an unknown sort column; SQL syntax and apostrophes in the filter match literally; REQ-024 replaced by REQ-066
- 2026-12-09 (orchestrator): PR #327 review (APPROVE on 9d33b0a3), finding 6, open: the brief (docs/tasks/AIAD-437.md line 4) names REQ-053 for the RLS rules. RLS is REQ-066; REQ-053 is the role guard. Fix the brief in the next planning PR.
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (orchestrator): promote moved this task to ready (AIAD-192 is done). The hold of docs/plan.md stays: /sprint does not pick it until the Tech Lead's decisions on paging, the row limit and grouping are in this log.
- 2026-12-09 (planner): Brief line 4 fixed (PR #327 review, finding 6): RLS is REQ-066, the role guard is REQ-053.
- 2026-12-09 (orchestrator): Orchestrator decisions under the Tech Lead standing instruction of 2026-12-09: (1) Large means more than 1,000 rows. Without paging parameters POST /api/query returns at most the first 1,000 rows and totalRows; with table it returns one page. (2) The parameters live in the request item (QueryItem.table), not in WidgetQuery. No change of the widget spec, spec_version or widget-spec.schema.json. (3) No server-side grouping in this task; a large result has no grouping (frontend part is AIAD-438). (4) Build now, without a dependency on AIAD-198: the paging wraps the compiled SQL, and the tests use synthetic rows.
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): For AIAD-438: server mode sorts by the database order of the column (numbers as numbers, text by the database collation, NULLs last in both directions) with every result column as tie-breaker. The browser table and the CSV export (table_rules.py) still use the natural, case-insensitive order, so a large table in server mode can sort text differently from its export. The export was left as it is. Also: a dimension column (person, client, ...) holds an ID today, so sort and filter on it work on the ID text; the CTE names columns by position because the compiled SQL does not alias dimension_id.
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (backend-engineer): PR #376
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): one PR of 409 changed lines (246 of them tests), a little above the 400-line target. PR #376, Bot review APPROVE on de48fc37.
