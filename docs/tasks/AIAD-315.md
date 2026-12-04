# AIAD-315: Report sync and data status per tenant and connector in the deploy summary (counts only)

**Story:** AIAD-25 · **Requirement IDs:** REQ-013, REQ-058, REQ-078 · **Labels:** backend, devops · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Infrastructure and production config: it changes `deploy/deploy.sh` (always-check path) and adds an owner-role CLI that reads every tenant. The output goes to GitHub Actions logs, so it must contain counts, states and error classes only, never a record, a name or a source error text (REQ-078).
**Depends on:** none
**Branch:** `feat/AIAD-315-data-status` off `development`
**ADRs:** ADR-001 (stack), ADR-008 (real data outside production), ADR-012 (widget spec), ADR-015 (minimum width 1280 px)
**Origin:** Tech Lead request 2026-12-04: the pages look like wireframes; build them from the design boards and make Dev show real data, ahead of the remaining Sprint 2 feature tasks (`docs/plan.md` §13).

## Goal
After every Dev and Staging deploy, the JSON summary of `deploy/deploy.sh` has a `data` block that shows, per tenant and connector: enabled, credentials present, the last sync run of each job type (status, finished time, error class), the open and failed jobs per kind, and row counts of the raw, core, curated and index tables, plus the state of the `worker` container. Agents and the Tech Lead can then see why Dev shows no data without VPN access or a database login.

## Context
- Why: Dev (https://aiad-dev.code-invention.com) is VPN-only. Agents see Dev only through the deploy summary of the `deploy-dev.yml` run (`deploy` skill). Today nobody can tell from outside whether the MOCO and TeamOS syncs ran, failed or never started. The Tech Lead stored the MOCO and Notion credentials on Dev on 2026-12-01 (`hasCredentials: true`).
- Code facts (checked 2026-12-04):
  - The scheduler (`backend/src/aiad/sync/scheduler.py`) enqueues `sync.incremental` only for enabled connectors with a successful backfill and no backfill cursor, and `sync.reconcile` at 02:00 Europe/Berlin. Nothing enqueues a first backfill: an Admin calls `POST /api/admin/connectors/{source}/sync` (`backend/src/aiad/admin/connectors.py`), and the backfill waits for `BACKFILL_QUIET_HOURS`.
  - A connector is enabled with `PUT /api/admin/connectors/{source}` (`enabled`, and for `notion` `projectsDatabaseId`/`clientsDatabaseId`).
  - The worker builds the AI provider at start-up; with a wrong AI setting it restarts in a loop and `deploy.sh` still reports `ok` (runbook "Worker start-up settings").
  - Tables: `app.connector`, `app.connector_credential` (only "present", never the value), `app.sync_run`, `app.sync_cursor`, `app.job`, `raw.record`, the `core.*` tables (people, time entries, clients, projects, documents, chunks), `curated.agg_hours_daily`, `curated.agg_capacity_daily`, and the curated views.
- Approach:
  1. New module `backend/src/aiad/ops/data_status.py` with `async def data_status(engine) -> dict` that runs as the owner role (like `_moco_areas` in `backend/src/aiad/cli.py`, `owner_database_url()`), loops over `app.tenant`, and returns only counts, booleans, enum states, timestamps and error classes. For `sync_run` errors, return the error class or code column only; if the table has only free text, return `"error": true`.
  2. New CLI command `aiad data-status` (prints one JSON line).
  3. `deploy/deploy.sh`: after the `eval` step, run `docker compose exec -T api aiad data-status` (skip when the command does not exist, like the eval step) and a worker status with only four fields: `State`, `Health` and `ExitCode` from `docker compose ps --format json worker`, and `RestartCount` from `docker inspect --format '{{.RestartCount}}' <worker container>`. Build the `worker` object from these four fields only: the raw `docker compose ps` JSON (it has the image, command, labels and ports) is never copied into the summary or the Actions log. Add `"data": <json>` and `"worker": {"state", "health", "exitCode", "restartCount"}` to the summary line. A failure of this step never fails the deploy: it sets `"data": null` and prints a warning.
  4. `docs/runbook.md`: a section "Data status in the deploy summary" that explains each field and the usual causes (connector disabled, no backfill queued, backfill waiting for quiet hours, worker restarting, no mapping to core).
- Files to change or add: `backend/src/aiad/ops/__init__.py`, `backend/src/aiad/ops/data_status.py`, `backend/src/aiad/cli.py`, `backend/tests/ops/test_data_status.py` (synthetic tenants, `aiad seed-synthetic` style fixtures), `deploy/deploy.sh`, `deploy/tests/test_deploy.py` (+ fixtures), `docs/runbook.md`.
- Repository layout: `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`), `deploy/` (Compose, VM scripts).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Gap analysis: `docs/design/ui-gap-analysis.md`. Plan: `docs/plan.md` §13.
- Requirement text and acceptance criteria: `docs/requirements.md` (`### REQ-013`, `### REQ-058`, `### REQ-078`).

## Constraints
- No real data in logs (REQ-078, REQ-070): only counts, booleans, states, timestamps and error classes. No names, titles, IDs of source records, URLs or error messages from sources. A test asserts that the output of a seeded tenant contains none of the seeded names.
- Read-only: the command never writes. It uses the owner role only because the per-tenant views are under RLS; document that in the module docstring.
- The deploy result stays as it is: the new step cannot turn an `ok` deploy into `failed`.
- One PR into `development`, Conventional Commits, under 400 changed lines. `deploy/` is an always-check path: name it in the PR.
- Synthetic data only in tests and fixtures (ADR-008).
- `docs/runbook.md`: AIAD-316 (same batch) also edits it. This task owns its new section "Data status in the deploy summary". AIAD-316 adds its runbook change only after this task has merged (rule in `docs/plan.md` §13, batch 1).

## Out of scope
- Fixing the blockers that the status shows (AIAD-316 and AIAD-327).
- The Admin sync overview API and screen (AIAD-201, AIAD-202, sprint 3).
- Alerts on failed syncs (AIAD-209).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a seeded synthetic tenant with one enabled connector, one successful backfill and rows in core and curated, when `aiad data-status` runs, then the JSON has that tenant with `enabled`, `hasCredentials`, the last run per job type, job counts per kind and state, and non-zero table counts (REQ-013, REQ-058).
- [ ] Given seeded names and titles, when the command runs, then none of them appears in the output (REQ-078).
- [ ] Given the worker container, when `deploy.sh` builds the summary, then the `worker` object has exactly the keys `state`, `health`, `exitCode` and `restartCount`, and no other field of `docker compose ps` appears in the output (deploy test).
- [ ] Given a deploy where `aiad data-status` fails or does not exist, when `deploy.sh` runs, then the summary has `"data": null` and the status is unchanged (deploy test).
- [ ] Given the next Dev deploy after the merge, when the Orchestrator reads the `deploy-dev.yml` run summary, then it shows the `data` and `worker` blocks for Dev; the Orchestrator copies the per-connector state (no counts of personal data needed beyond row counts) into a comment on AIAD-327.
- [ ] Tests: pytest (`@pytest.mark.req("REQ-013")`) and the deploy tests. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/ops && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-315 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
