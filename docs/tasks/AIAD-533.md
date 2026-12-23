# AIAD-533: Show open, completed and overdue Asana tasks per project as dashboard widgets

**Story:** AIAD-488 · **Requirement IDs:** REQ-019, REQ-020, REQ-024, REQ-028, REQ-033, REQ-066, REQ-077, REQ-098 · **Labels:** backend, frontend, data · **Estimate:** M
**Risk:** risk:medium — A migration adds one curated view. The view changes no stored data and has no personal data: it has no task name and no person column. It has the same row-level security as the other curated views. No auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-532
**Branch:** `feat/AIAD-533-asana-task-widgets` off `development` · **Approx. changed lines:** 400 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator; the scope decision is in OQ-58 D1 of `docs/open-questions.md`).

## Goal
Management sees the Asana work in dashboard widgets. Before this task, the Asana tasks are in `core.work_item` (AIAD-532) and no screen shows them. A user who syncs Asana expects the open, the overdue and the completed tasks, in total and for each project. This brings Asana to the level of Jira.

## Context
- Migration 0069 adds the view `curated.v_work_item`: one row for each work item and project, with the subtype, the completed flag and time, the created time, the due date, the overdue flag, the project name and the client ID of the project.
- The backlog item names a view `curated.v_task_status` with one row per project and counts only. The view of this task has one row per task and project. Reason: the total must count a task of two projects once, and the drill-down must return the records behind a figure. A view of counts per project can do neither.
- The metric compiler has three task metrics on this view: `open_tasks`, `overdue_tasks` and `task_status` (the open, the overdue and the completed tasks). Each one takes no dimension, or the dimension `project`.
- A task is overdue when it is open and its due date is before today. Today is the date in the time zone Europe/Berlin, as for the Jira figures.
- The drill-down of a task metric reads the same view. A task of two projects is one record for each project.
- The add-widget dialog lists four ready Asana widgets when Asana is connected: **Open tasks**, **Overdue tasks**, **Open tasks per project** and **Tasks per project**.

## Constraints
- A task metric shows the state of now: it takes no time range and no global filter (as `delivery_health` and the deal metrics).
- The view has no task name, no text and no person (REQ-077, REQ-098). The project name is in `backend/tests/compliance/pii_columns.yaml` as reviewed and not personal.
- The state of a task is its completed flag, not its section, and a task of two projects counts in each project. Both rules are a proposal of the main session until the Tech Lead confirms them (OQ-58 D1 in `docs/open-questions.md`, changed 2026-12-23).
- The Jira figures do not change: no Asana task is in `core.issue`.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups from the review of PR #454 (AIAD-531), in this PR
- `docs/api/openapi.yaml`: the description of `POST /api/query` names the rows "No stage" and "No person" with a null key, and the description of `rowKeys` covers each metric with a dimension.

## Follow-ups from the review of PR #455 (AIAD-532), in this PR
- The synthetic data generator writes each Asana task as a work item with one link for each project, so the Asana widgets show data on a seeded tenant.
- A test runs the backfill of migration 0068 as the owner for two tenants that share a task ID and a project ID. Each tenant keeps its own work item and link.
- `tests/metrics/test_asana_isolation.py` counts and removes the rows of its tenant only.

## Out of scope
- An Asana dashboard that the application creates after the first import (AIAD-535).
- Asana tasks on the Client 360 page (AIAD-536).
- Task names, assignees and sections.

## Done when
- [x] Given open, overdue and completed tasks in two Asana projects, then the result per project has one row for each project with the three counts (REQ-019, REQ-024).
- [x] Given a task of two projects, then it counts in each project and once in the total.
- [x] Given an open task with a due date before today, then it counts as overdue. A completed task is never overdue.
- [x] Given a time range or the dimension `person`, then the query returns 422.
- [x] Given a selected project, then the drill-down returns its tasks without a name and without a person (REQ-028, REQ-077).
- [x] Given a user without the Management role, or another tenant, then the view gives no row (REQ-019, REQ-066).
- [x] The Metrics page describes each new figure (REQ-020).
- [x] Given no Asana connection, then the Asana widgets are not offered. Given an Asana connection, then one click saves the metric and its grouping (REQ-033).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/metrics tests/agent/tools tests/dashboards tests/compliance` and `cd frontend && npx vitest run`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-533 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
