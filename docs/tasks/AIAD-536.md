# AIAD-536: Show the Asana tasks of the linked projects and the deal stage names on the client page

**Story:** AIAD-42 · **Requirement IDs:** REQ-030, REQ-098, REQ-077 · **Labels:** backend, frontend, data · **Estimate:** M
**Risk:** risk:high — Migration 0072 adds the curated view `curated.v_client_360_tasks` and replaces `curated.v_client_360_deal`. `aiad_app` and `aiad_ai` can read a curated view, and the tenant isolation of the view depends on row-level security. The views store no data and hold no personal data (counts, project names and stage names). No stored data changes. No sign-in change. The reviews of PR #454 and PR #456 gave view-only migrations the label `risk:high`. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-533 (the view `curated.v_work_item`), AIAD-535 (migration order: 0072 follows 0071)
**Branch:** `feat/AIAD-536-client-page-across-apps` off `development` · **Approx. changed lines:** 430 of code and tests, plus docs (350 at the start; the review fix and the follow-ups of PR #458 added the rest)
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator; the words are in the notes of REQ-030 in `docs/requirements.md`).

## Goal
A user who links an Asana project to a project of a client expects the Asana work on the page of that client. Before this task, the client page read no Asana data, and the deals part showed the HubSpot ID of a stage. After this task, the client page shows the open, the overdue and the completed tasks of each linked Asana project, and the name of each deal stage.

## Context
- An Asana project links at project level, as a Jira project does: `core.source_ref` has a row with `entity_type = 'project'` and `source = 'asana'` for an AIAD project, and the AIAD project names the client.
- `curated.v_client_360_tasks` (migration 0072) has one row for each client and linked Asana project. It reads `curated.v_work_item`, so the rules of the task metrics apply: the state of a task is its completed flag, a task is overdue when it is open and its due date is before today in Europe/Berlin, and a task of two projects counts in each project.
- `curated.v_client_360_deal` now gives `COALESCE(stage_label, stage)`: the stage name from HubSpot, or the stage ID when AIAD has no name.
- `GET /api/clients/{id}/360` has the new section `tasks` with the shape of the other sections (`status` and `projects`), plus `totals` (open and overdue tasks of the client). A client without a linked Asana project gets `no_linked_record`.
- The totals count a task of two linked Asana projects once. The API reads them from `curated.v_work_item` with a count of distinct tasks. The header figure **Open tasks** shows the totals, not the sum of the project rows.
- The client page shows the Asana parts only when the tenant has the Asana connector on: the badge **Asana**, the figure **Open tasks** and the part **Asana tasks**. The pattern is the pattern of Jira and HubSpot on that page.

## Constraints
- Counts and project names only. No task name, no assignee and no internal ID of a work item reach the API (REQ-077, REQ-098).
- The MOCO part stays off the page. The Tech Lead removed it on 2026-12-15, because AIAD has no MOCO client records. To bring the hours back is a decision of the Tech Lead.
- The API has no URL for an Asana link. The page shows no link to an Asana project.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups of the review of PR #458 (AIAD-535)
The review of PR #458 approved the PR with four findings that do not block. This task handles them.
- The docstring of migration 0071 and the brief of AIAD-535 now say that the title list of `app.ensure_prebuilt_dashboard` also loses the title 'Capacity and Delivery'. The PR text of #458 has the same sentence.
- The test of a failed incremental run now also checks that no `dashboards.seed_app` job is queued.
- A test covers the app card of a ready dashboard without the name of an app (the neutral mark).
- Not changed: the app-dashboard job and the Management Overview job are queued in one transaction. A failure rolls back both, and no job row stays. The next successful sync of the source then queues both again, so a transaction of its own gives no extra safety here.

## Review of PR #459, first round
- Blocking: the header figure **Open tasks** added the project rows, so a task of two linked Asana projects counted twice. Fix: the API gives `tasks.totals` from a count of distinct tasks, and the header shows the totals. An integration test seeds one task in two linked Asana projects. A frontend test gives totals that differ from the sum of the rows.
- Not blocking: a test now checks that `aiad_app` and `aiad_ai` have SELECT on `curated.v_client_360_tasks`.

## Out of scope
- The joined project widget with the figures of all linked apps (AIAD-537).
- A list of the tasks of a project, and Asana people.
- A change of the Jira part or the Notion part.

## Done when
- [x] Given a client with a project that an Asana project links to, then the section `tasks` has one row for each linked Asana project with the open, the overdue and the completed tasks (REQ-030, REQ-098).
- [x] Given one task in two linked Asana projects of a client, then each project row counts the task, and `tasks.totals` counts it once. The header figure shows the totals (REQ-030).
- [x] Given a client without a linked Asana project, or an Asana link at client level, then the section `tasks` is `no_linked_record`.
- [x] Given an Asana project of another tenant, then its tasks do not count (REQ-052).
- [x] Given a deal in a stage with a name, then the deals section gives the name. Given a stage without a name, then it gives the stage ID.
- [x] Given the roles `aiad_app` and `aiad_ai`, then both can read the new view, and a role without the Management role reads no row.
- [x] Given a tenant with Asana, then the page shows the badge, the figure and the part. Given a tenant without Asana, then the page shows no Asana text.
- [x] End-to-end check: `cd backend && uv run pytest -q tests/api/test_client360.py tests/compliance` and `cd frontend && npx vitest run src/features/client360`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-536 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
