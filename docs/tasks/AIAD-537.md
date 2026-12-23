# AIAD-537: Show one row for each AIAD project with the figures of its linked apps as a dashboard widget

**Story:** AIAD-42 · **Requirement IDs:** REQ-019, REQ-024, REQ-028, REQ-033, REQ-053, REQ-066 · **Labels:** backend, frontend, data · **Estimate:** M
**Risk:** risk:high — Migration 0073 adds the curated view `curated.v_project_360`. `aiad_app` and `aiad_ai` can read a curated view, and the tenant isolation of the view depends on row-level security. The view stores no data and holds no personal data (counts, hours and project names). No stored data changes. No sign-in change. The reviews of PR #454 and PR #456 gave view-only migrations the label `risk:high`. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-533 (the view `curated.v_work_item`), AIAD-536 (migration order: 0073 follows 0072)
**Branch:** `feat/AIAD-537-joined-project-widget` off `development` · **Approx. changed lines:** 490 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator; the words are in the notes of REQ-019 in `docs/requirements.md`).

## Goal
An Admin links the projects of MOCO, Jira and Asana to one AIAD project on the page Map projects. Before this task, no screen used these links across apps: each app had its own widgets. After this task, one widget shows each AIAD project with the figures of all its linked apps in one row.

## Context
- `curated.v_project_360` (migration 0073) has one row for each AIAD project and each app (MOCO, Jira or Asana) with a confirmed link (`core.source_ref`, `entity_type = 'project'`). A row has the names of the linked projects of its app, and the figures of its app only, over all its linked projects: `hours_30d` (MOCO, the last 30 days up to today in Europe/Berlin), `open_issues` and `overdue_issues` (Jira, from `curated.v_delivery_health`), `open_tasks` and `overdue_tasks` (Asana, from `curated.v_work_item`). The figures of the other apps are NULL.
- The grain is the app, not the linked project. An Asana task can be in two projects. With one row for each linked Asana project, the sum of an AIAD project would count such a task twice. The view counts distinct tasks over the linked Asana projects, as the totals of the task metrics do (the review of PR #459 found the same error on the client page). A time entry and an issue have one project, so their figures are plain sums.
- The metric `project_overview` sums the rows of an AIAD project. A sum over NULL values is NULL, so a project without a link to an app shows no figure for that app.
- The metric always groups by the project. A source project can link to two AIAD projects, so the rows have no total. The compiler has the new rule `grouped_only` for this: a query without the dimension returns 422.
- The drill-down of a row has one record for each linked app, with the names of the linked projects and the figures. The records sum to the row.
- The metric has three sources. The connector rule of the frontend hid a widget when one of its gated sources was not connected. No metric had two sources before, so the rule for that case was open. It is now: a widget with two or more gated sources shows when one of them is connected. For a widget of one source, nothing changes.
- The add-widget dialog and the new-dashboard dialog have the new group **Across apps** with the ready widget **Projects across apps**. The custom widget form does not list the metric, because the metric has no KPI form.
- The Metrics page shows the definition with the source text "MOCO, Jira, Asana" (the definition source `apps`).

## Constraints
- Counts, hours and project names only. No person, no task name and no issue text (REQ-077).
- The view reads confirmed links only. A link suggestion gives no row (REQ-017).
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups of the review of PR #459 (AIAD-536)
The second review of PR #459 approved the PR with two findings that do not block. This task handles them.
- A new test checks what the downgrade of migration 0072 restores: after a downgrade to 0071, the definition of `curated.v_client_360_deal` has no `stage_label`, and `curated.v_client_360_tasks` is gone (`backend/tests/db/test_client360_tasks_view.py`).
- The brief of AIAD-536 now gives the real size: about 430 changed lines of code and tests.

## Review of PR #460, first round
The first review approved the PR with four findings that do not block. No later PR of this work exists, so this PR handles them and gets a second review.
- `docs/architecture.md`, the list of the curated views: the entry of `v_project_360` now says one row for each AIAD project and app.
- The docstring of `metrics/drilldown.py` now says one record for each linked app.
- `docs/api/openapi.yaml`: the description of `Metric.source` names the value `apps`.
- The downgrade test also checks that `curated.v_project_360` is gone after the downgrade.

## Out of scope
- A project page of its own. The widget is the joined view of a project for now.
- HubSpot and Notion figures in the row: both link at client level, and the client page shows them (AIAD-536).
- A choice of the period of the hours.
- The widget on the Management Overview. A user adds it from the dialog.

## Done when
- [x] Given two MOCO projects, a Jira project and two Asana projects that link to one AIAD project, then the widget has one row for that project with the hours of the last 30 days, the open and overdue issues and the open and overdue tasks (REQ-019).
- [x] Given one task in two Asana projects that link to one AIAD project, then the row of that project counts the task once.
- [x] Given an AIAD project with a Jira link only, then its MOCO and Asana figures are empty.
- [x] Given an AIAD project with a link suggestion and no confirmed link, then the widget has no row for it.
- [x] Given a query without the dimension project, or with a filter or a time range, then the API returns 422 (REQ-024).
- [x] Given a selected row, then the drill-down returns one record for each linked app, and the figures of the records sum to the row (REQ-028).
- [x] Given another tenant, a user without the Management role, or no role, then no row is visible (REQ-053, REQ-066).
- [x] Given a tenant with Jira or Asana, then the dialog shows the group **Across apps**. Given MOCO alone, then it does not (REQ-033).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_project_overview.py tests/metrics/test_definitions.py tests/compliance` and `cd frontend && npx vitest run src/features/dashboards src/widgets`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-537 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
