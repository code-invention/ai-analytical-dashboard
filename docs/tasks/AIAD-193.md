# AIAD-193: Add server-side CSV export with formula escaping

**Story:** AIAD-37 · **Requirement IDs:** REQ-025, REQ-053 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Exports per-person records (time entries, owners) as CSV (PR #6 review). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-147
**Branch:** `feat/AIAD-193-csv-export-formula-escape` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`POST /api/query/export` returns CSV of exactly the rows and columns the user may see with the current filters; values starting with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'`.

## Decision before start (Tech Lead)
Do not start this task before the Tech Lead decides this point. The Orchestrator records the decision in the log of item AIAD-193. (Added 2026-12-09, planner, PR #327 review round 2.)
- The question: REQ-025, acceptance criterion 2, says that the file contains "exactly the rows and columns that I am allowed to see with the current filters". The contract (`docs/api/openapi.yaml`, `POST /api/query/export`, about line 325) takes only `query` (`WidgetQuery`) and `globalFilters`. The table widget of AIAD-192 (`frontend/src/widgets/DataTable.tsx`) also has its own text filter (case-insensitive "contains" over all cells, TanStack `includesString`) and a sort per column. These two are not in the request, so the file holds all rows of the widget query with the global filters, not the rows that the user sees.
- Option (a), recommended by the Orchestrator: the export request also carries the table's text filter and sort, so that the file matches what the user sees.
  - Request body: `query`, `globalFilters`, `tableFilter` (string, at most 200 characters, optional) and `sort` (optional: the result column and `asc` or `desc`). Grouping and the page do not change the file: it holds all matching rows, not only the current page.
  - The server filter must match the browser filter. Compare the text of each cell as the browser shows it (JavaScript `String(value)`: `1.5`, and an integer without `.0`), case-insensitive. A test with a decimal number and a mixed-case text proves it.
  - Impact: this task also changes `docs/api/openapi.yaml` (the export request body). The estimate goes from S to M (about 100 more lines: filter, sort, tests), and the token price from ≈0.6M to ≈1.3M. AIAD-437 (server-side sort, filter and paging) needs the same filter and sort rules: the first of the two to merge owns the shared function, and the other reuses it.
- Option (b): keep the contract. The file holds all rows of the widget with the global filters. The Tech Lead records that REQ-025, criterion 2, means the dashboard filters (a change request to the criterion text).

## Context
- Files to change or add:
  - `backend/src/aiad/api/query.py` (export route), `backend/src/aiad/metrics/csv_export.py`
  - `backend/tests/metrics/test_csv_export.py`
  - `docs/api/openapi.yaml` (the export request body), only with option (a) of the decision above.
- File overlap: AIAD-194 (drill-down) and AIAD-437 (server-side sort, filter and paging) also change `backend/src/aiad/api/query.py`. Do not run this task in the same batch as AIAD-194 or AIAD-437.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-025`, `### REQ-053`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a cell `=HYPERLINK(...)`, when exported, then the CSV holds `'=HYPERLINK(...)` (REQ-025).
- [ ] Given an Admin-only user, when exporting, then AIAD returns 403 (REQ-053).
- [ ] With option (a) of the decision: given a table filter and a sort, when exported, then the file holds only the matching rows in that order, also for a decimal number and a mixed-case text (REQ-025). With option (b): the PR body names the decision.
- [ ] Tests: Unit and integration tests; names contain REQ-025. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-025")`, or `REQ-025` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_csv_export.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-193 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
