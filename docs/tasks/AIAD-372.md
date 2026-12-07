# AIAD-372: Start the first import after business hours or now (OQ-51 a), with audit

**Story:** AIAD-357 · **Requirement IDs:** REQ-092, REQ-007, REQ-011, REQ-012, REQ-002 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 321)
**Risk:** risk:medium — It changes when a backfill runs inside business hours (shared source quota). The quota share and the job priority do not change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-367
**Branch:** `feat/AIAD-372-first-import-start-now` off `development` · **Approx. changed lines:** 160
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin can start the first import of a source at once; every other backfill keeps the quiet-hours rule.

## Context
- Today `POST /api/admin/connectors/{source}/sync` with `kind: backfill` calls `queue_backfill` (`backend/src/aiad/sync/backfill.py`), which waits for the end of `BACKFILL_QUIET_HOURS` (`preferred_start`).
- Add `startNow: bool = false` to `SyncBody` (422 with any kind other than `backfill`). "First import" = the source has no `app.sync_run` row with `job_type = backfill` and `status = success`. Rules (OQ-51 a, docs/architecture.md §5.2 "Data sources page" "First import"): `startNow` on a first import queues the low-lane backfill with `run_after = now`; when a backfill job of the source waits and has not started, `startNow` moves its `run_after` to now and returns 202 (so "Finish" then "Start now" works, and there is still one job); a running backfill or a source with a successful backfill gives 409.
- The low lane (REQ-012) and the request budget share (REQ-011) stay as they are; do not change `sync/queue.py` priorities.
- Write the audit row `connector.import_started_now` (helper `backend/src/aiad/admin/audit.py`).
- Add `GET /api/admin/connectors/first-import-window` → `{insideBusinessHours, startsAt}` (Europe/Berlin), so step 4 can say "starts today at 18:00" before it queues. Update `docs/api/openapi.yaml`.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-092`, `### REQ-007`, `### REQ-011`, `### REQ-012`, `### REQ-002`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No change to the scheduler or the quota code.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The step 4 UI.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given 10:00 Europe/Berlin and no `startNow`, then the job has `run_after` = 18:00 Europe/Berlin of that day (REQ-092).
- [ ] Given 10:00 and `startNow` on a first import, then one low-lane job with `run_after <= now` exists and one `connector.import_started_now` audit row exists (REQ-092, REQ-002).
- [ ] Given a waiting job and `startNow`, then 202, still one job, and its `run_after <= now` (REQ-092).
- [ ] Given a running backfill or an earlier successful backfill, then `startNow` gives 409 (REQ-092).
- [ ] Given 20:00, then `first-import-window` says `insideBusinessHours: false` (REQ-092).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-092")`, or `REQ-092` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_first_import.py tests/sync/test_backfill.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-372 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
