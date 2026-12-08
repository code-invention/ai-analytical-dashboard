# AIAD-377: Create the standard dashboards automatically after the first successful import

**Story:** AIAD-359 · **Requirement IDs:** REQ-094, REQ-029, REQ-031, REQ-052 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 329)
**Risk:** risk:high — A migration adds a SECURITY DEFINER function owned by `aiad_owner` and a grant to `aiad_worker` (database roles, row-level security), and it shares dashboards with users. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-377-auto-seed-standard-dashboards` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
When the first import of any source of a tenant ends with success, AIAD creates the Management Overview and the Capacity and Delivery dashboards for the tenant and shares them with its Management users. No IT Operations step and no command line step is needed.

## Context
- Today: `aiad seed-dashboards <tenant>` (`backend/src/aiad/cli.py` `_seed_dashboards`, `backend/src/aiad/dashboards/prebuilt/__init__.py` `_seed`) runs as `aiad_owner`, because `aiad_app` cannot insert the system owner into `app.user_account`. It resets the dashboard (delete and insert). `docs/runbook.md` has it as AIAD-327 step 7.
- **Decided (Tech Lead 2026-12-07 via main session: Q5 a):** a new migration adds the SECURITY DEFINER function `app.ensure_prebuilt_dashboard(title text, widgets jsonb)`, owned by `aiad_owner`, `SET search_path` fixed, EXECUTE granted to `aiad_worker` only. It takes the tenant from `app.tenant_id` (never an argument), creates the system owner user (`system:prebuilt-dashboards`) when missing, creates the dashboard and its widgets only when no dashboard with that title and owner exists (never a reset, never a copy), and shares it with every user of the tenant whose roles hold `management`. The worker passes the spec JSON of `load_management_overview()` and `load_capacity_delivery()`, so the Python package stays the only spec source.
- Rejected options: give the worker the owner engine (breaks least privilege, ADR-003); create the dashboards at tenant creation (empty dashboards before the data arrives); keep the CLI step (the Tech Lead decision of 2026-12-07 forbids it).
- Job: after a backfill run ends with `success`, the backfill handler (`backend/src/aiad/sync/backfill.py`) enqueues the job kind `dashboards.seed` with dedupe key `dashboards.seed`. Register the handler in `build_registry` (`backend/src/aiad/worker.py`); it runs on the worker engine with the tenant context (`backend/src/aiad/tenancy/worker.py`).
- Add `GET /api/admin/prebuilt-dashboards` → `{state: "none" | "pending" | "created" | "failed"}` (from the job table and the dashboards) and `POST /api/admin/prebuilt-dashboards/retry` (queues the job; 409 when it is open). Update `docs/api/openapi.yaml`.
- The CLI stays for the delivery team (reset after a spec change). Update `docs/runbook.md`: the seed is automatic; step 7 of the Dev setup is only a reset tool now.
- Design: docs/architecture.md §5.2 "Data sources page" ("Standard dashboards").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-094`, `### REQ-029`, `### REQ-031`, `### REQ-052`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The function holds no tenant argument and grants nothing to `aiad_app`.
- Tech Lead 2026-12-08 (main session): allows the grant of app.prebuilt_dashboard_count() to aiad_app (admin role, tenant from session, count only), as an exception to the brief constraint 'grants nothing to aiad_app'.
- The job is idempotent: a second run changes nothing and keeps the dashboard IDs.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Sharing with a Management user who signs in for the first time later: the follow-up task (sprint 3).
- The page notice with "Try again": its own frontend task.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a tenant without prebuilt dashboards, when a backfill ends with success, then one `dashboards.seed` job is queued, and after it runs both dashboards exist and are shared with each Management user (REQ-094).
- [ ] Given both dashboards, when a later backfill ends, then the dashboard IDs and widgets are the same and no copy exists (REQ-094).
- [ ] Given only one of the two dashboards, then the job creates only the missing one (REQ-094).
- [ ] Given `aiad_app`, when it calls the function, then Postgres denies it; given the tenant context of tenant A, then the function cannot create a dashboard for tenant B (REQ-052).
- [ ] Given a failed job, then the state is `failed`, and "retry" queues a new job (REQ-094).
- [ ] The migration upgrades and downgrades; the CLI tests stay green.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-094")`, or `REQ-094` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/dashboards tests/sync/test_backfill.py tests/admin/test_prebuilt_dashboards.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-377 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
