# AIAD-128: Build the Postgres job queue with fair lanes, the worker loop and the APScheduler enqueuer

**Story:** AIAD-24 · **Requirement IDs:** REQ-012, REQ-008, REQ-001 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Cross-tenant table with RLS exceptions. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-127
**Branch:** `feat/AIAD-128-job-queue-worker-scheduler` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`app.job` (tenant, lane `high|low`, kind, payload, dedupe key, run_after, attempts, lease) with dequeue by `FOR UPDATE SKIP LOCKED`: high lane first, then the tenant with the oldest `last_served_at`; `WORKER_CONCURRENCY` slots with one slot high-lane only; exponential retries; APScheduler only enqueues.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/queue.py`, `sync/worker.py`, `sync/scheduler.py`
  - `backend/migrations/versions/0006_job_queue.py`
  - `backend/tests/sync/test_queue.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-012`, `### REQ-008`, `### REQ-001`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- `aiad_worker` sees jobs of all tenants; `aiad_app` sees its tenant only (architecture §3.2).
- Review finding 1 (PR #5): no `FOR ALL` policy. `aiad_worker` gets `FOR SELECT` and `FOR UPDATE` on `app.job` across tenants (dequeue and lease), `FOR INSERT` with a tenant match, `FOR DELETE` only for finished jobs older than the retention; `aiad_app` gets `FOR INSERT` and `FOR SELECT` with a tenant match.
- The job wrapper sets the job's tenant context (tenancy task) before any data work.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] `deploy/compose.yaml` and the code agree on the worker entry point: either `python -m aiad.worker` runs the worker, or this PR changes the compose `worker` command to the module it builds (PR #17 review).
- [ ] Given a queued backfill and a queued incremental job, when a worker is free, then it takes the incremental first (REQ-012).
- [ ] Given same-lane jobs of tenants A and B, when workers take jobs, then they alternate A, B, A, B.
- [ ] Given a backfill that fills the low lane, when an incremental job is queued, then the high-only slot runs it within one poll interval.
- [ ] Given `pg_policies` on `app.job`, when listed, then no policy uses `FOR ALL`.
- [ ] Tests: Integration tests with two concurrent workers; names contain REQ-012. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-012")`, or `REQ-012` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_queue.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-128 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
