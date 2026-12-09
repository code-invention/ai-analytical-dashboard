# AIAD-401: Start now keeps the retry wait of a failed import, and answers 409 while an import runs

**Story:** AIAD-357 · **Requirement IDs:** REQ-092 · **Labels:** backend · **Estimate:** S · **Sprint:** none yet (rank 2906.5; `docs/plan.md` proposes sprint 3, not applied; the Tech Lead decides)
**Risk:** risk:medium — the job queue path of the first import; no migration, no new grant, no change of the `app_requeue` policy. If the fix needs a migration, relabel the item and the PR `risk:high` before the PR opens. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-372 is done)
**Branch:** `fix/AIAD-401-start-now-retry-wait` off `development` · **Approx. changed lines:** 120 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-401.md`.

## Goal
"Start now" moves only a first-import job that has not started yet. A job that failed and waits for its retry keeps its wait, and the Admin gets a clear 409. A start-now request that finds an open job it cannot move answers 409, not 202.

## Context
- Why: `_MOVE_WAITING` in `backend/src/aiad/sync/backfill.py` (lines 111-114) moves every `queued` backfill of the source to `now()`. After a rate-limit or quota error the worker puts the job back as `queued` with `run_after = now() + delay` (`_RETRY` in `backend/src/aiad/sync/queue.py`, lines 72-76), so start-now skips the backoff. `start_backfill_now` (lines 123-157) returns `"exists"` when it can neither move nor create a job, and the sync endpoint answers 202 `{"queued": false}` for it (`backend/src/aiad/admin/connectors.py`, about lines 425-454).
- Files to change:
  - `backend/src/aiad/sync/backfill.py`: add `AND attempts = 0` to `_MOVE_WAITING`. Add an outcome `"retry_waiting"` to `StartNow`: a `queued` job with `attempts > 0` exists. Check it after `_MOVE_WAITING` and before `_RUNNING`. Keep the second `_MOVE_WAITING` call at the end and the `"exists"` outcome.
  - `backend/src/aiad/admin/connectors.py` (sync endpoint, the `startNow` branch): answer 409 for `"retry_waiting"` with the detail "The import failed and starts again soon." and 409 for `"exists"` with "The import is already running.". Do not write an audit row for them.
  - `docs/api/openapi.yaml` (the 409 of `POST /api/admin/connectors/{source}/sync`, about line 1011): name both cases.
  - `backend/tests/admin/test_first_import.py`: a job back in `queued` with `attempts = 1` and `run_after` in the future keeps its `run_after` and the answer is 409; a start-now that ends in `"exists"` answers 409; the existing tests stay green (the move of a waiting job with `attempts = 0`, line 95).
  - `backend/tests/sync/test_backfill.py`: unit tests of the new outcome, if the admin tests do not cover each branch.
- The frontend shows the problem detail of a 409 in step 4 of the connect dialog already; check it in `frontend/src/features/data-sources/sync.ts`, and note on the item if it does not. No frontend change in this task.
- File overlap: AIAD-381 (in flight) and AIAD-434 change `connectors.py` and `openapi.yaml`; AIAD-439 changes `backend/tests/admin/test_first_import.py` (its credential set-up). Do not run this task in the same batch as AIAD-434 or AIAD-439. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-007 (job queue). Requirement text: `docs/requirements.md`, `### REQ-092`.

## Constraints
- No migration; the `app_requeue` policy (migration 0038) stays as it is.
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The retry delays of the worker.
- Any frontend change.

## Done when
- [ ] Given a first-import job back in `queued` after a failed try (`attempts > 0`, `run_after` in the future), when the Admin sends start-now, then the answer is 409 "The import failed and starts again soon." and `run_after` is unchanged (REQ-092).
- [ ] Given a waiting job with `attempts = 0`, then start-now moves it to now and answers 202, as before (REQ-092).
- [ ] Given a start-now that finds an open job it cannot move, then the answer is 409 "The import is already running." (REQ-092).
- [ ] No audit row is written for a 409.
- [ ] Tests carry `@pytest.mark.req("REQ-092")`; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_first_import.py tests/sync/test_backfill.py` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-401 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
