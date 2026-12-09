# AIAD-433: Standard dashboards for a tenant that imported before 2026-12-08, and a "Create now" action in the state none

**Story:** AIAD-359 · **Requirement IDs:** REQ-094, REQ-076 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 3 (rank 2930)
**Risk:** risk:medium — a change in the sync worker path (it queues one more job type after a successful incremental sync); no migration, no new permission, no personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-377 and AIAD-378 are done)
**Branch:** `fix/AIAD-433-seed-dashboards-after-sync` off `development` · **Approx. changed lines:** 190 (tests included) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-433.md`.

## Goal
A tenant whose first imports finished before the Dev deploy of AIAD-377 gets the two standard dashboards after its next successful incremental sync, without an IT Operations step. While the state is `none` and an import is finished, the Data sources page says so and offers "Create now".

## Context
- Why: only `run_backfill` queues the `dashboards.seed` job (`backend/src/aiad/sync/backfill.py`, `queue_seed`, lines 211-223). The incremental sync (`backend/src/aiad/sync/incremental.py`, `run_incremental`, line 66) and the reconcile do not, and migration 0041 queued no job for a tenant with data. `GET /api/admin/prebuilt-dashboards` (`backend/src/aiad/admin/prebuilt_dashboards.py`, `_state`, lines 31-37) then gives `none`, and `frontend/src/features/data-sources/StandardDashboardsNotice.tsx` shows the waiting text with no action.
- Files to change or add:
  - `backend/src/aiad/dashboards/seed_job.py`: a function `queue_seed_once(session, tenant_id) -> bool` that enqueues `dashboards.seed` (lane `low`, `dedupe_key=KIND`) only when the tenant has no `app.job` row of kind `dashboards.seed` in any state. Reason for this rule: every tenant that imported after 2026-12-08 has such a row from its backfill, so nothing changes for it; and a tenant whose Admin deleted a standard dashboard does not get it back on each sync. The worker runs as `aiad_worker`, and row-level security does not scope its reads of `app.job` (`backend/migrations/versions/0010_job_queue.py`, line 79: policy `worker_select ... USING (true)`). So the query must filter explicitly: `WHERE tenant_id = :tenant_id AND kind = 'dashboards.seed'`. Without the filter, a seed job of another tenant stops the seed of this tenant.
  - `backend/src/aiad/sync/backfill.py`: keep `queue_seed` as it is (a backfill always queues, as AIAD-377 decided).
  - `backend/src/aiad/sync/incremental.py`: after the run row closes as success (after the `async with` block, as in `run_backfill`), call `queue_seed_once` in its own `run_job`, and log `dashboards_seed_enqueue_failed` on an error without failing the sync (the same pattern as `backfill.py` lines 216-223).
  - `backend/tests/sync/test_incremental.py`: an incremental success queues one `dashboards.seed` job when the tenant has none; a second success queues no second job; a tenant with a `done` seed job gets none; a failed incremental run queues none; a seed job of another tenant does not stop the seed of this tenant (cross-tenant test). Marker `@pytest.mark.req("REQ-094")`.
  - `frontend/src/features/data-sources/StandardDashboardsNotice.tsx`: a prop `importDone: boolean` from `DataSources.tsx` (true when one connector has `firstImport.state === 'succeeded'` or `lastSuccessAt != null`). In the state `none` with `importDone`, show the neutral text "The standard dashboards are not on the Dashboards page." and a "Create now" button that calls the existing retry mutation (`useRetryPrebuiltDashboards`, `POST /api/admin/prebuilt-dashboards/retry`). Keep the focus handling of the "Try again" button. Without `importDone`, keep the current text.
    The text must be true in both cases of the state `none`: no seed job ran yet, or a seed job is `done` and an Admin deleted one or both standard dashboards (`_state` in `prebuilt_dashboards.py` then also gives `none`, because the count is below 2). Do not say that AIAD never created them. "Create now" in the second case creates the missing dashboards again; that is the Admin's choice (PR #327 review, finding 1, fixed 2026-12-09).
  - `frontend/src/features/data-sources/DataSources.tsx` (line 70): pass `importDone`.
  - `frontend/src/features/data-sources/strings.ts` (`standardDashboards`, line 57): the two new strings.
  - `frontend/src/features/data-sources/data-sources.test.tsx`: `[REQ-094]` tests for the two `none` texts, the action, the 409 answer ("already being created" is not an error) and the focus after the action.
- Interfaces: no API change. `POST /api/admin/prebuilt-dashboards/retry` answers 202 or 409 (`docs/api/openapi.yaml`).
- File overlap: AIAD-422 changes `StandardDashboardsNotice.tsx`, `DataSources.tsx`, `strings.ts` and `data-sources.test.tsx`; AIAD-382, 387 and 388 change `DataSources.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-007 (job queue). Requirement text: `docs/requirements.md`, `### REQ-094`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/10-admin-documents-c-d.png` (template C), `docs/design/boards/05-components.png` to `05-components-3.png` (alert, button), `docs/design/boards/06-interaction-states.png`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a). Minimum width 1280 px (ADR-015). axe in Chromium (AIAD-416).
- No migration, no new grant. The seed job stays idempotent (`app.ensure_prebuilt_dashboard`).
- The rule depends on the `dashboards.seed` rows staying in `app.job`. Migration 0010 (`backend/migrations/versions/0010_job_queue.py`, lines 88-91, policy `worker_delete`) allows the worker to delete `done` or `failed` jobs older than 7 days. On `development` at 1880eaf6 no code deletes `app.job` rows (search: `grep -rn "DELETE FROM app.job" backend/src`), so the rows stay today. Choice: keep the job-row rule and name the dependency; do not add a durable marker. Reasons: a durable marker (a column or table) needs a migration, which this task does not have; and the state of the notice (`_state` in `prebuilt_dashboards.py`, lines 31-37, AIAD-377) already reads the newest `dashboards.seed` row, so a purge of those rows would break the notice too, not only this rule. A later job-retention purge must keep the `dashboards.seed` rows, or first add a durable marker for both. Put this dependency in the docstring of `queue_seed_once` and in the PR body, so that a later purge task sees it.
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- All copy in `frontend/src/features/data-sources/strings.ts`, English, ASD-STE100. No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- A seed after a reconcile run.
- The double announcement of the notice text (AIAD-422).
- Running the seed on Dev by hand (the workaround in the item stays possible).

## Done when
- [ ] Given a tenant with a successful import and no `dashboards.seed` job, when an incremental sync ends with success, then one `dashboards.seed` job is queued, and the next success queues none (REQ-094).
- [ ] Given a tenant with a `dashboards.seed` job in any state, then an incremental success queues none (REQ-094). The docstring of `queue_seed_once` names the dependency on the kept job rows (see Constraints).
- [ ] Given tenant A with a `dashboards.seed` job and tenant B without one, when an incremental sync of tenant B ends with success, then tenant B gets one seed job: `queue_seed_once` filters on `tenant_id` (REQ-094).
- [ ] Given a failed incremental run, then no seed job is queued, and a failed enqueue does not fail the sync.
- [ ] Given the state `none` and a finished import, then the notice shows the new text and "Create now"; selecting it calls the retry endpoint and the notice shows the pending text; given no finished import, the notice shows the current text and no action (REQ-094, REQ-076).
- [ ] Given a `done` seed job and an Admin who deleted one standard dashboard, then the state is `none`, the notice shows the same neutral text and "Create now", and no text says that AIAD did not create the dashboards (REQ-094).
- [ ] Screenshot of the new `none` notice at 1280 px and at 200% in the PR body, saved in `docs/design/screens/aiad-433/`, next to the board 05 alert crop. No waiver.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_incremental.py tests/sync/test_backfill.py tests/admin/test_prebuilt_dashboards.py` with `AIAD_TEST_DATABASE_URL` set, and `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-433 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
