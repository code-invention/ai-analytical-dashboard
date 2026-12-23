# AIAD-535: Create one dashboard per connected app after its first import, and test that each synced entity has a screen

**Story:** AIAD-41 · **Requirement IDs:** REQ-029, REQ-052, REQ-083, REQ-094 · **Labels:** backend, frontend · **Estimate:** M
**Risk:** risk:high — Migration 0071 replaces two SECURITY DEFINER functions. `app.ensure_prebuilt_dashboard` is the only way for the worker role to create a dashboard of the system owner, so a change to it is a change to a privilege boundary. The change adds five titles to its list and removes the title 'Capacity and Delivery' of the dashboard that migration 0060 removed; the rest of the function is unchanged. No stored data changes. No personal data. No sign-in change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-531, AIAD-533, AIAD-534 (the metrics of the widgets; migration order: 0071 follows 0070)
**Branch:** `feat/AIAD-535-app-dashboards` off `development` · **Approx. changed lines:** 400 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator; the words are in the notes of REQ-094 in `docs/requirements.md`).

## Goal
A user who syncs an app expects a screen for that app. Before this task, the user must build that screen: the ready widgets exist, and no dashboard shows them. After this task, each connected app has a ready dashboard with the name of the app, and a test stops a connector from storing an entity that no screen shows.

## Context
- `backend/src/aiad/dashboards/prebuilt/` has one spec file for each app: `moco.json`, `notion.json`, `jira.json`, `hubspot.json` and `asana.json`. The widgets are ready widgets of the add-widget dialog, with the same titles. Each widget uses a metric of that app only, so no widget needs a second connector.
- The job `dashboards.seed_app` creates the dashboard of one app. A backfill and an incremental sync queue it after they end with success, once for each tenant and source. The rule is the rule of `queue_seed_once`: a job of that source in any state stops a second one.
- The job calls `app.ensure_prebuilt_dashboard`. The function creates a dashboard only for a title in its list. Migration 0071 adds the five titles.
- `app.prebuilt_dashboard_count()` counted each dashboard of the system owner. The Admin state of the standard dashboards reads it. With an app dashboard, the state was `created` while the Management Overview was missing. The function now counts the Management Overview only.
- The Dashboards page shows the app dashboards in the part "From your apps", above the tabs. The search of the top bar lists them. The Home page lists the dashboards of the user before the ready dashboards.
- The test `backend/tests/dashboards/test_app_dashboards.py` has the list `SCREENS`: for each entity that a connector stores, the metrics of the app dashboard that show it, another page, or the reason for the gap.

## Constraints
- An app dashboard is view-only, has the system owner and is shared with the Management users of the tenant, as the Management Overview (REQ-094).
- No Admin notice and no retry endpoint for the app dashboards: the next sync of a source without a job row queues the job.
- The titles are the names of the apps. A user can give a dashboard of their own the same title: the page finds an app dashboard by the system owner and the title, never by the title alone.
- The job runs as `aiad_worker`. `aiad_app` cannot call the function (REQ-052).
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Known gaps that the coverage test names
The test lists these stored entities as gaps, each with its reason. A gap is a decision to take later, not a fault of this task.
- MOCO: `employment` (utilization is deferred), `task`, `budget`, `invoice`, `planned_billing`, `cost_rate` (their metrics are deferred, REQ-019).
- Jira: `issue_status_change` (no view reads the status changes).

## Follow-ups of the review of PR #457 (AIAD-534)
The review of PR #457 approved the PR with three findings that do not block. This task fixes them.
- Migration 0071 revokes SELECT on `curated.v_absence_day` and `curated.v_absence_daily` from `aiad_ai`. The parser check of the chat tools was the only control on these views. The test of REQ-067 names the two views as the exception to "SELECT on each curated relation".
- The docs name the route that stays open: `aiad_ai` can read `curated.agg_capacity_daily`, and with the MOCO area `employments` on, a weekday without a row can show a day of absence. If the chat may read that table is a decision of the Tech Lead.
- The text of the chat tool `propose_changes` limits a donut of `absence_days` to the dimension person.

## Out of scope
- A project page and a client page across apps (AIAD-536).
- New metrics. A dashboard shows only what the compiler has today, so the Jira dashboard has one widget.
- A command or an endpoint that resets an app dashboard.

## Done when
- [x] Given the first successful backfill or incremental sync of an app, then a job for the dashboard of that app is queued, and the job creates the dashboard with the widgets of its spec file and shares it with the Management users only (REQ-094).
- [x] Given a second sync, or a job of that app in the state done or failed, then no second job is queued.
- [x] Given a failed sync, or a source without a spec file, then no job is queued.
- [x] Given an app dashboard and no Management Overview, then the Admin state is not `created`.
- [x] Given a connector entity without an entry in `SCREENS`, then the coverage test fails.
- [x] Given the downgrade of migration 0071, then the function has the old title list and both functions keep their grants (REQ-052).
- [x] Given app dashboards, then the Dashboards page lists them in "From your apps" with a link each, and the search lists them (REQ-083).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/dashboards tests/admin/test_app_dashboard_job.py tests/admin/test_prebuilt_dashboards.py tests/sync/test_incremental.py tests/db/test_app_dashboard_titles.py` and `cd frontend && npx vitest run`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-535 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
