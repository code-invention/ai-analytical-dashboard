# AIAD-414: Test the cause-chain walk of the sync run error class and store the same class in the job queue

**Story:** AIAD-365 · **Requirement IDs:** REQ-088, REQ-058, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** not planned (rank 2912)
**Risk:** risk:medium — It changes the error class that every sync job writes to the job queue. No migration, no auth or configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-414-error-class-walk` off `development` · **Approx. changed lines:** 100 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-08 (planner), from the PR #291 review (AIAD-403, head b1418ad), findings 1, 2 and 3. None blocked the merge.

## Goal
Tests prove that the cause-chain walk of `error_class` always ends and stores the correct class. The walk stops at the end of the chain or at an exception that it saw before, not after a fixed number of steps. The worker writes the same class to `app.job.last_error` as `record_run` writes to `app.sync_run.error`.

## Context
- `backend/src/aiad/sync/runs.py`, `error_class` (about lines 28-40): it follows `__cause__` for at most 5 steps and returns `SourceAccessRejected` when it finds an `httpx.HTTPStatusError` with status 401 or 403; otherwise the class name of the outer exception. A 401 wrapped more than 4 levels deep shows `sync_failed` without notice. Change the loop: keep a set of the `id()` of each exception seen, and stop at `None` or at an exception already seen. Keep a comment that says why the set exists (a `__cause__` cycle).
- `backend/src/aiad/sync/worker.py` (about line 113): `queue.fail(engine, job, type(error).__name__)` writes `HTTPStatusError` for a 401, while `app.sync_run.error` holds `SourceAccessRejected`. Use `error_class(error)` for the `queue.fail` value. The `job_failed` log line keeps `type(error).__name__` (it helps a developer, and it holds no data). `_ERROR_TYPE` in `backend/src/aiad/sync/queue.py` accepts `SourceAccessRejected`.
- Tests: `backend/tests/sync/test_runs.py` (the cause-chain tests start at about line 197) and `backend/tests/sync/test_worker.py`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-088`, `### REQ-058`, `### REQ-077`.

## Constraints
- Only a class name is stored, never a status text, URL, header or secret (REQ-077).
- No new dependency, no migration. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- `__context__` (implicit chaining) and `ExceptionGroup`: the brief of AIAD-403 asked for `__cause__` only.
- Any change to the messages or to the Data sources overview.

## Done when
- [ ] Given a 404 `HTTPStatusError` wrapped in a `RuntimeError` (`raise RuntimeError() from err`), then the run stores `RuntimeError` (REQ-058).
- [ ] Given two exceptions whose `__cause__` point at each other, then `error_class` returns and gives the outer class name (REQ-058).
- [ ] Given a 401 `HTTPStatusError` wrapped six levels deep, then the run stores `SourceAccessRejected` (REQ-088).
- [ ] Given a job whose work raises a 401 `HTTPStatusError`, then `app.job.last_error` is `SourceAccessRejected`; given a `ValueError`, then it is `ValueError` (REQ-077).
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_runs.py tests/sync/test_worker.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-414 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
