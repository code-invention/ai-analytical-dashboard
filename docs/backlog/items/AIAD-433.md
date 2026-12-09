---
key: AIAD-433
type: bug
title: "Standard dashboards: a tenant that imported before 2026-12-08 never gets
  them, and the page offers no action"
status: done
parent: AIAD-359
labels:
  - backend
  - frontend
  - risk:medium
  - sprint-3
estimate: M
rank: 2930
pr: "371"
---
Environment: dev; `development` at 2e1a6e6 (AIAD-377 merged in PR #293, AIAD-378 in PR #305). Found by the main session on 2026-12-09 from a question of the Tech Lead about the notice on the Data sources page. Found in the code; not reproduced on the Dev database, because the main session has no access to it.

## Steps to reproduce
1. Use a tenant whose first imports ended with success before the Dev deploy of AIAD-377 (2026-12-08), and for which IT Operations did not run `aiad seed-dashboards <tenant>`.
2. Let the regular incremental syncs run.
3. Open the Data sources page as an Admin.

## Expected / Actual
Expected: the tenant gets the two standard dashboards (Management Overview, Capacity and Delivery) without an IT Operations step (REQ-094, last criterion), or the Admin can start the creation on the page.

Actual: the notice stays at "AIAD creates the standard dashboards after the first import." and nothing happens.
- Only `run_backfill` queues the `dashboards.seed` job (`backend/src/aiad/sync/backfill.py`, the `queue_seed` step at the end). The incremental sync and the reconcile do not queue it, and migration 0041 queues no job for a tenant that has data already.
- `GET /api/admin/prebuilt-dashboards` gives the state `none` for this tenant: it has fewer than two standard dashboards and no `dashboards.seed` job (`backend/src/aiad/admin/prebuilt_dashboards.py`).
- `StandardDashboardsNotice.tsx` shows "Try again" only in the state `failed`. In the state `none` the page has no action, and the text says that the Admin must wait for an import that is already done.

Workaround: a new backfill of any source of the tenant (for example AIAD-432), a `POST /api/admin/prebuilt-dashboards/retry` call, or `aiad seed-dashboards <tenant>` by IT Operations.

Fix direction (the engineer and the reviewer can choose a different one):
- Backend: also queue `dashboards.seed` when an incremental sync ends with success and the tenant has fewer than two standard dashboards. The dedupe key `dashboards.seed` and `app.ensure_prebuilt_dashboard` already prevent a second job and a second copy. Do not queue it on every run when the dashboards exist.
- Frontend: in the state `none`, when at least one source has a finished import, show a different text and a "Create now" action that calls the retry endpoint. Keep the current text when no import is finished.
- Tests: a worker test that an incremental success queues the job only while the dashboards are missing; a component test for the two `none` texts and the action; the REQ-094 marker on each.

Severity: minor (only tenants that imported before 2026-12-08 are affected; only Dev exists today, and a workaround exists)

Linked story: AIAD-359, requirements: REQ-094, REQ-076

Risk: risk:medium (a change in the sync worker path; no migration, no new permission) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: main session 2026-12-09, code check of `backfill.py`, `prebuilt_dashboards.py` and `StandardDashboardsNotice.tsx` on `development` at 2e1a6e6.

Planning (2026-12-09): brief `docs/tasks/AIAD-433.md` · ≈190 lines · ≈1.0M tokens. Estimate S → M (backend and frontend with tests, ≈190 lines). The worker queues the seed only when the tenant has no `dashboards.seed` job in any state, so a dashboard that an Admin deleted does not come back on each sync. The query filters on `tenant_id` explicitly, because RLS does not scope `aiad_worker` reads of `app.job` (`0010_job_queue.py`, line 79); a cross-tenant test proves it. The rule needs the `dashboards.seed` rows to stay in `app.job`: migration 0010 (lines 88-91) allows the worker to delete done or failed jobs after 7 days, but no code does so on `development` at 1880eaf6. The brief keeps the job-row rule and names the dependency as a Constraint (a durable marker needs a migration, and the notice state of AIAD-377 reads the same rows). REQ-076 added (the new action).

## Areas likely touched
- `backend/src/aiad/dashboards/seed_job.py` (`queue_seed_once`), `backend/src/aiad/sync/incremental.py`.
- `backend/tests/sync/test_incremental.py`.
- `frontend/src/features/data-sources/StandardDashboardsNotice.tsx`, `DataSources.tsx`, `strings.ts`, `data-sources.test.tsx`.
- `docs/design/screens/aiad-433/` (new).

## Dependencies
- AIAD-377
- AIAD-378

## Log
- 2026-12-09 (orchestrator): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): PR #327 review round 3: the seed rule depends on kept dashboards.seed rows (0010 allows a purge after 7 days; no code purges today); named as a Constraint, no durable marker
- 2026-12-09 (orchestrator): PR #327 review (APPROVE on 9d33b0a3), finding 1, open: the 'none' notice text in the brief (docs/tasks/AIAD-433.md line 19) is wrong when an Admin deleted a standard dashboard after a done seed job. Use a neutral text, or add a Done-when case for that state. Fix the brief in the next planning PR, before this task starts.
- 2026-12-09 (planner): Brief fixed (PR #327 review, finding 1): the none notice uses a neutral text that is also true after an Admin deleted a standard dashboard, with a Done-when case for that state.
- 2026-12-09 (planner): backlog -> ready
- 2026-12-09 (planner): backlog -> ready by hand: a bug with a brief and no open dependency; promote moves only tasks.
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #371
- 2026-12-09: No Artifact tool in this run: design.url and design.design_system_url were not read. Used existing Alert and Button components with semantic tokens (Orchestrator decision).
- 2026-12-09 (orchestrator): Review finding 3: the design Artifact was not read. The read failed. Under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), the build uses the board PNG files and the existing components, with no new style.
- 2026-12-09 (orchestrator): in_review -> done
