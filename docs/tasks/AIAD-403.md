# AIAD-403: Store a separate error class for a 401 or 403 from a source in the sync run row and show it as access_rejected

**Story:** AIAD-365 · **Requirement IDs:** REQ-088, REQ-090, REQ-058, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 316.5, after AIAD-201)
**Risk:** risk:medium — changes the run log writer of every sync job and the cause that the Data sources card shows. No auth change, no migration (`app.sync_run.error` is text already), no personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-201
**Branch:** `fix/AIAD-403-sync-run-access-rejected` off `development` · **Approx. changed lines:** 120 · **Tokens:** ≈0.5M
**Planned:** 2026-12-08 (planner). Follow-up of the AIAD-201 review (PR #283).

## Goal
When a sync run fails because the source answers 401 or 403, the run row stores its own error class, and the overview API shows the `access_rejected` message for it. Any other HTTP error shows the general `sync_failed` message.

## Context
- Today `record_run` in `backend/src/aiad/sync/runs.py` stores only `type(exc).__name__` in `app.sync_run.error` (no record content, REQ-077). A failed `raise_for_status()` in a connector (`backend/src/aiad/connectors/{moco,jira,teamos,hubspot}/connector.py`) raises `httpx.HTTPStatusError`, so a 401, a 403, a 404 and a 500 all store `HTTPStatusError`.
- AIAD-201 (PR #283) adds `backend/src/aiad/admin/access_messages.py`. Its `RUN_FAILURE_CLASSES` maps only `RateLimitedError` (to `rate_limited`). Every other stored class, `HTTPStatusError` included, falls back to `sync_failed`. So a 401 or 403 shows the general message, not "did not accept the key". `run_failure(source, error)` turns the stored class into `failureClass` and the message. `backend/src/aiad/admin/sync_overview.py` uses it for the card status of `GET /api/admin/connectors` and for the run history `GET /api/admin/sync-runs` (`failureClass` in `docs/api/openapi.yaml`). Read the merged AIAD-201 code first; names can differ slightly from PR #283.
- The access test already tells 401 and 403 apart: `_status_class` in `backend/src/aiad/sync/access_check.py`. Keep the run-row rule simple: 401 or 403 means rejected access.
- Change:
  1. In `record_run`, when the exception is an `httpx.HTTPStatusError` (also when it is the `__cause__` of the raised exception) with a response status 401 or 403, store the class name `SourceAccessRejected` in place of `HTTPStatusError`. Keep the name in a module constant. Store no status text, URL or header. The name must pass `_ERROR_TYPE` in `backend/src/aiad/sync/queue.py` if the job queue stores it too.
  2. In `access_messages.py`, add `SourceAccessRejected` to `RUN_FAILURE_CLASSES` and map it to `access_rejected`. Keep the fallback: `HTTPStatusError` (any other HTTP error) still shows `sync_failed`.
  3. Old run rows that hold `HTTPStatusError` keep `sync_failed`. That is correct: AIAD cannot know their status code.
- Requirement text: `docs/requirements.md`, `### REQ-088` (card shows "Sync failed" with the plain cause), `### REQ-090` (one reviewed message list), `### REQ-058`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/`, `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No migration and no new column. If you find that a migration is needed, stop and tell the Orchestrator: the label must change to `risk:high`.
- No error text, status line, URL, header or secret in the run row or the logs (REQ-070, REQ-077).
- Message text stays in the reviewed list in `access_messages.py`; do not add a new message.
- Synthetic data only in tests (ADR-008). The repository is public: no real tenant name, host name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Other failure classes for runs (address not found, time-out and so on). Note them as a comment on the item if you see a need.
- The access test (`access_check.py`); it is correct.
- Frontend changes; the card shows the message that the API returns.

## Done when
- [ ] Given a sync job whose source answers 401, when the run fails, then `app.sync_run.error` is `SourceAccessRejected`, and the overview shows `failureClass: access_rejected` with the `access_rejected` message (REQ-088, REQ-090).
- [ ] Given the same with 403, then the same result (REQ-088, REQ-090).
- [ ] Given a source that answers 404 or 500, when the run fails, then the error stays `HTTPStatusError` and the overview shows `failureClass: sync_failed` with the general message (REQ-058).
- [ ] Given a rate limit error, then the overview still shows `rate_limited`; given a stopped cleanup, still `cleanup_stopped`.
- [ ] Given any failed run, then the run row and the log hold no status text, URL or secret (REQ-077).
- [ ] Tests carry their requirement ID (`@pytest.mark.req("REQ-088")` and so on), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync tests/admin/test_sync_overview.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-403 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
