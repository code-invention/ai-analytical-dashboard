# AIAD-201: Add the Data sources overview API: status, last successful sync, record counts, first-import state and run history

**Story:** AIAD-365 · **Requirement IDs:** REQ-088, REQ-058, REQ-007, REQ-013, REQ-053 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 316)
**Risk:** risk:high — A migration adds a SECURITY DEFINER function that counts rows across row-level security for an Admin (database roles, RLS). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-138, AIAD-368
**Branch:** `feat/AIAD-201-sync-overview-api` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
`GET /api/admin/connectors` returns per source the card data of REQ-088: status, paused flag, last successful sync, last run, record counts per entity type and the first-import state. `GET /api/admin/sync-runs?source=&limit=` lists the recent runs (REQ-058).

## Context
- Today `list_connectors` in `backend/src/aiad/admin/connectors.py` returns `source`, `enabled`, `hasCredentials`, `filters`. Runs: `app.sync_run` (`backend/src/aiad/model/sync.py`, `job_type`, `status`, `started_at`, `ended_at`, `error` class name, `counts`). Jobs: `app.job` (`backend/src/aiad/sync/queue.py`).
- Add per source: `status` (`not_connected` without stored access; `sync_failed` when the last finished run of any kind failed; else `connected`), `paused` (`config.paused`, false until the Manage API ships), `lastSuccessAt`, `lastRun` `{kind, status, startedAt, endedAt, durationMs, failureClass, message}`, `counts` `{entity: n}`, `firstImport` `{state: none|scheduled|running|succeeded|failed, runAfter, endedAt, counts}`.
- `lastRun.failureClass` and `message`: map the stored error class to a failure class and its message from `backend/src/aiad/admin/access_messages.py` (`RateLimitedError` → `rate_limited`, an HTTP 401 class → `access_rejected`, `MassDeleteStopped` (AIAD-351) → a message that AIAD stopped a cleanup and an Admin must confirm it; any other class → a general message "The last sync failed. Try again later. If it fails again, contact IT Operations." without the class name).
- `counts`: a new migration adds the SECURITY DEFINER function `core.admin_source_counts()`: no tenant argument; it reads the tenant from `app.tenant_id`, checks the `admin` role like the functions of migrations 0027 and 0030, and returns `(source, entity, n)` from `raw.record` (counts only, REQ-053). `aiad_app` has no grant on `core` and RLS hides business rows from an Admin, so a direct query does not work.
- Add `GET /api/admin/sync-runs?source=&limit=` (default 20, at most 100, newest first; same run fields). Update `docs/api/openapi.yaml`. Design: docs/architecture.md §5.2 "Data sources page" ("Overview").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-088`, `### REQ-058`, `### REQ-007`, `### REQ-013`, `### REQ-053`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No record value, source ID or error text in any response (REQ-053, REQ-070).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The request budget per source (it needs AIAD-275; the cards do not show it).
- The UI.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given no stored access, then `status = not_connected`; given a failed last reconcile after a successful incremental, then `sync_failed` with a message; given only successful runs, then `connected` (REQ-088).
- [ ] Given 3 time entries and 2 people in `raw.record` of tenant A and rows of tenant B, then the counts of tenant A are `{time_entry: 3, person: 2}` and hold nothing of tenant B (REQ-088, REQ-053).
- [ ] Given a waiting backfill job, then `firstImport.state = scheduled` with `runAfter`; a locked job gives `running`; a successful backfill run gives `succeeded` with its counts (REQ-088).
- [ ] Given 30 runs, then `sync-runs?limit=20` returns the 20 newest with their results (REQ-058).
- [ ] Given a non-Admin, then both endpoints answer 403; `aiad_app` cannot call the function without the `admin` role context.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-088")`, or `REQ-088` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_sync_overview.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-201 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
