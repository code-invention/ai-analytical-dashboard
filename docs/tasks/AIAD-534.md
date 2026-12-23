# AIAD-534: Show MOCO absences and TeamOS projects as dashboard widgets

**Story:** AIAD-31 · **Requirement IDs:** REQ-019, REQ-020, REQ-024, REQ-027, REQ-028, REQ-033, REQ-037, REQ-066, REQ-077 · **Labels:** backend, frontend, data · **Estimate:** M
**Risk:** risk:high — Personal data. A migration adds two curated views that show the days of absence of each person, with the name of the person, to Management. The views have the row-level security of the other curated views, and the chat tools refuse them. A third view shows the projects of a source and holds no personal data. No stored data changes. No auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-533 (migration order only: 0070 follows 0069)
**Branch:** `feat/AIAD-534-absence-and-project-widgets` off `development` · **Approx. changed lines:** 450 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator).

## Goal
Management sees two more kinds of stored data in dashboard widgets. Before this task, AIAD stores the MOCO absences and the TeamOS projects, and no widget shows them. A user who syncs MOCO expects the absence days for each person and team. A user who syncs Notion expects the number of projects, for each status and for each client.

## Context
- Migration 0070 adds three views. `curated.v_absence_day` has one row for each person and day of absence. `curated.v_absence_daily` has the shape of `curated.v_hours_daily`: one row per day and dimension value, for the dimensions person and team. `curated.v_source_project` has one row for each project of a source, with the names of its status and its client.
- The metric compiler has two new metrics. `absence_days` has a period, as the hours: a metric now names its view, its dimensions (person and team) and the dimension that a total sums. `notion_projects` shows the state of now, for all projects, for each client or for each status.
- The key of a status row is a UUID made from the status text, because the drill-down API takes a UUID (as the stage key of AIAD-531).
- The drill-down of `absence_days` reads `curated.v_absence_day`, so the records sum to the figure. The drill-down of `notion_projects` reads the Notion rows of `curated.v_source_project`.
- The add-widget dialog lists three ready absence widgets under MOCO and three ready Notion widgets. The Notion widgets show only when Notion is connected.
- The chat tool `propose_changes` names each metric that a widget can use, so the chat can add a widget of each kind. This closes a gap of AIAD-531 and AIAD-533 too.

## Constraints
- An absence has no client and no project: `absence_days` takes the dimensions person and team only. The client filter of a dashboard does not apply to it, and the result says so (`filter_not_applicable:client`, REQ-027).
- Two absences of one person on one day count as one day. A day with an absence of half a day counts as one day: AIAD does not store the half-day mark.
- The absence views hold dates and names, and no reason: `core.absence` has no absence type (REQ-077). The name columns are in `backend/tests/compliance/pii_columns.yaml` and in the PII inventory (`docs/architecture.md` §9).
- The chat model does not read absence days. `run_curated_sql` refuses the two absence views, and `get_metric` refuses `absence_days`. Reason: the PII inventory names Management as the reader of absence data, and no decision gives it to the chat model. A widget that the chat adds shows the figures to the user only: the chat tools return the widget, never its rows. The Tech Lead decides if the chat may read absence days.
- The hours figures must not change.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups of the review of PR #456 (AIAD-533)
The last review of PR #456 approved the PR with four findings that do not block. This task fixes them.
- The ETag of `POST /api/query` now covers the date of today in Europe/Berlin. An overdue figure changes at midnight without a sync, and a widget got a 304 with the count of the day before.
- The boundary test of the overdue rule reads the view in two session time zones that are far from Berlin, so it fails if the view uses the date of the session.
- The `compareRows` text of the API description names the task metrics and `notion_projects` as snapshot metrics.
- A test runs the chat tool `get_metric` on `task_status` for each project and checks that a row has counts and a project name only.

## Out of scope
- A MOCO dashboard and a Notion dashboard that the application creates after the first import (AIAD-535).
- Projects of Jira and Asana as a metric. The view `curated.v_source_project` has their rows for a later task (AIAD-536).
- Half-day absences and the absence type.

## Done when
- [x] Given absences of three persons in the period, then `absence_days` counts each person and day once, as a total and for each person (REQ-019, REQ-024).
- [x] Given a person in a team and a person in no team, then the result per team has a row for the team and a row "No team" (REQ-019).
- [x] Given a date filter or a person filter, then `absence_days` counts the matching days only. Given a client filter, then the result does not change and names the filter as not applicable (REQ-027).
- [x] Given the dimension project or client, then `absence_days` returns 422, and the hours metrics keep their four dimensions.
- [x] Given a selected team or person, then the drill-down returns the days of absence with the name of the person and of the teams (REQ-028).
- [x] Given Notion projects with a status and a client, then `notion_projects` counts them as a total, for each status and for each client. A project of another source does not count (REQ-019, REQ-024).
- [x] Given a selected status or client, then the drill-down returns its Notion projects (REQ-028).
- [x] Given a user without the Management role, or another tenant, then the three views give no row (REQ-066).
- [x] Given a chat question, then `get_metric` refuses `absence_days` and `run_curated_sql` refuses the two absence views (REQ-037, REQ-077).
- [x] The Metrics page describes each new figure (REQ-020).
- [x] The add-widget dialog lists the new ready widgets, and one click saves the metric and its grouping. The Notion widgets show only with the Notion connector (REQ-033).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/metrics tests/agent tests/dashboards tests/compliance tests/api tests/isolation` and `cd frontend && npx vitest run`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-534 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
