---
key: AIAD-538
type: task
title: "Show the app name in the records of Projects across apps, and add the
  follow-up tests of PR #460"
status: done
parent: AIAD-42
labels:
  - frontend
  - backend
  - risk:low
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/465
---
## Goal
The records of the widget **Projects across apps** show the name of each app (MOCO, Jira, Asana), not its internal key. A table widget of an uploaded file keeps the text of a column `source` as it is. The task also adds the tests that the second review of PR #460 asked for.

## Areas likely touched
- `frontend/src/features/dashboards/DrilldownPanel.tsx`, `frontend/src/widgets/format.ts`, `frontend/src/strings.ts`
- `backend/tests/db/`, `backend/tests/metrics/test_compiler.py`

## Acceptance checks
- Given the records of a row of **Projects across apps**, then the column **App** shows MOCO, Jira or Asana (REQ-028).
- Given a table widget with a column `source`, then the heading and the cells show the text of the data.
- Given a query for `project_overview` without the dimension project, then a unit test of the compiler shows the error (REQ-024).
- Given a downgrade of migration 0073, then a test of its own shows that the view is gone (REQ-066).

## Dependencies
- AIAD-537

## Log
- 2026-12-23 (main-session): created
- 2026-12-24 (main-session): backlog -> in_progress
- 2026-12-24 (main-session): in_progress -> in_review
- 2026-12-24 (main-session): Review of PR #465: APPROVE on b82706e1. Open point, a nit that does not block: no test covers an unknown key in the column source of the records panel, and the lookup has no Object.hasOwn guard. The view gives moco, jira and asana only. Handle it with the next change of the panel.
- 2026-12-24 (main-session): in_review -> done
