---
key: AIAD-310
type: task
title: Run the management evaluation set per tenant on Staging
status: backlog
parent: AIAD-92
labels:
  - qa
  - risk:high
estimate: M
---
## Goal
The Staging deploy runs the management evaluation set (`aiad eval --set management`) for each live, non-eval tenant (`status = 'live' AND NOT is_eval`) and fails the deploy when a tenant scores below the ADR-013 threshold. AIAD-174 deferred this part, so REQ-080 ("at least 90% ... for each tenant" on Staging) stays partial until this item is done.

No owner password (TL decision relayed by the main session, 2026-12-04). `aiad_owner` stays migrations-only. The CLI change in `backend/src/aiad/cli.py`:
- Today `--set management` lists the tenants as `aiad_owner` (`engine("owner")`, `cli.py:189`, query at about line 207). Replace that with `app.worker_tenants()` (SECURITY DEFINER, EXECUTE granted to `aiad_worker` only, migration `0010_job_queue.py`) through the worker engine.
- `app.worker_tenants()` returns every tenant, onboarding and eval tenants included. So for each tenant, read its own `app.tenant` row as `aiad_app` with that tenant's context (RLS), and keep only `status = 'live' AND NOT is_eval`.
- The management cases already load through the worker engine (`cli.py:218`), and the agent tools run as `aiad_app` (`cli.py:192`).

On Staging, `deploy/deploy.sh` starts a one-off eval service with `docker compose run --rm`, and only on Staging. Under `AIAD_ENV=staging` that container needs `AIAD_WORKER_DB_PASSWORD`, `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` (`Settings` requires the last two outside dev, `config.py:98-104`). It never gets `AIAD_OWNER_DB_PASSWORD`.

No brief is needed yet; the planner writes `docs/tasks/AIAD-310.md` when the item is planned into a sprint.

Requirements: REQ-080 · Sprint: not planned

## Areas likely touched
- `deploy/deploy.sh` (start the one-off eval service on Staging only), `deploy/compose.yaml` and `deploy/.env.example` (the one-off eval service with `AIAD_WORKER_DB_PASSWORD`, `AIAD_APP_DB_PASSWORD`, `SESSION_SECRET`; always-check paths), `deploy/tests/`
- `backend/src/aiad/cli.py` (tenant list through `app.worker_tenants()` and per-tenant `aiad_app` reads instead of the owner engine), its tests, `eval/` (management cases per tenant)
- `docs/architecture.md` §3.3 (database roles: the one-off eval service uses `aiad_worker` and `aiad_app`; `aiad_owner` stays migrations-only)

## Acceptance checks
- Given each live, non-eval tenant on Staging, when the Staging deploy runs, then the management set runs for that tenant and the deploy fails if any tenant scores below the ADR-013 threshold (REQ-080). Onboarding and eval tenants are skipped.
- Given the Staging deploy, when the management set runs, then it runs in a one-off `docker compose run --rm` eval service that `deploy/deploy.sh` starts only on Staging.
- Given `deploy/compose.yaml`, when it is checked, then no service except `db` (initdb) and `migrate` gets `AIAD_OWNER_DB_PASSWORD`, and the eval container never does.
- Given `aiad eval --set management`, when it runs, then it opens no `aiad_owner` connection.

## Dependencies
- AIAD-174

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the per-tenant Staging part of REQ-080 that AIAD-174 deferred. Needs a brief after the owner-password decision.
- 2026-12-04 (planner): risk:medium -> risk:high (PR #206 review): it touches deploy/ and decides which container holds the BYPASSRLS owner password.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: on Staging, deploy.sh starts a one-off docker compose run --rm eval service; only that short-lived container gets the owner DB password, never the long-running api. No brief needed now.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: no owner password; tenants via app.worker_tenants() and per-tenant aiad_app reads (RLS); CLI change.
- 2026-12-04 (planner): Risk re-checked: stays risk:high, because it still changes deploy/ (compose and deploy.sh) and the CLI's database role use.
