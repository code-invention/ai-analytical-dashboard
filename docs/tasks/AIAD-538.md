# AIAD-538: Show the app name in the records of Projects across apps, and add the follow-up tests of PR #460

**Story:** AIAD-42 · **Requirement IDs:** REQ-028, REQ-024, REQ-053, REQ-066 · **Labels:** frontend, backend · **Estimate:** S
**Risk:** risk:low — A display change in the records panel, the removal of a display rule from the table widgets, and tests. No migration, no API change, no data change, no sign-in change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-537 (PR #460)
**Branch:** `fix/AIAD-538-project-overview-follow-ups` off `development` · **Approx. changed lines:** 110 of code and tests, plus the brief
**Planned:** 2026-12-23 (main session). The second review of PR #460 approved the PR with three findings that do not block, and asked for follow-ups in a PR of their own.

## Goal
A user who opens the records of a row of **Projects across apps** reads the name of each app. Before this task, the column **App** showed the internal key of the app, for example `jira`. After this task, it shows **Jira**.

## Context
- AIAD-537 put the rule "a cell of a column `source` shows the name of the app" into `frontend/src/widgets/format.ts`. That file formats the cells of the table widgets. The records panel (`DrilldownPanel.tsx`) does not use it, so the rule did not reach the records. The test of AIAD-537 checked the function, not the panel.
- The same rule did reach every table widget. A table widget can show an uploaded file. A file with a column `source` and the text `jira` showed **Jira**, and the heading showed **App** (finding 4 of the review).
- This task moves the rule into the records panel. Only the record views of the API reach that panel, and only the records of `project_overview` have a column `source`.
- Finding 2: the check of the 0073 downgrade was inside the test of migration 0072 (REQ-030). It is now a test of its own with the markers REQ-053 and REQ-066 (`backend/tests/db/test_project_360_view.py`).
- Finding 3: a unit test of the compiler now covers the rule `grouped_only`.

## Constraints
- No change of the API, of a view or of a migration.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Out of scope
- A general rule for headings of uploaded files that have the name of a query column (for example `hours`). The table widgets work this way since the first version.

## Done when
- [x] Given the records of a row of **Projects across apps**, then the heading is **App** and the cells show MOCO, Jira or Asana. A figure of another app stays empty (REQ-028).
- [x] Given a table widget with a column `source`, then the heading and the cells show the text of the data.
- [x] Given `project_overview` without the dimension project, then the compiler raises its error in a unit test (REQ-024).
- [x] Given a downgrade to 0072, then `curated.v_project_360` is gone, and an upgrade brings it back with its owner and its grants (REQ-053, REQ-066).
- [x] End-to-end check: `cd frontend && npx vitest run src/features/dashboards/DrilldownPanel.test.tsx src/widgets/table-cell.test.tsx` and `cd backend && uv run pytest -q tests/db/test_project_360_view.py tests/db/test_client360_tasks_view.py tests/metrics/test_compiler.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-538 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
