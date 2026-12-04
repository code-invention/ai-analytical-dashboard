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
The Staging deploy runs the management evaluation set (`aiad eval --set management`) for each live, non-eval tenant (`status = 'live' AND NOT is_eval`, `backend/src/aiad/cli.py`) and fails the deploy when a tenant scores below the ADR-013 threshold. AIAD-174 deferred this part, so REQ-080 ("at least 90% ... for each tenant" on Staging) stays partial until this item is done.

Owner password (TL decision relayed by the main session, 2026-12-04): `--set management` needs `AIAD_OWNER_DB_PASSWORD`. On Staging, `deploy/deploy.sh` starts a one-off eval service with `docker compose run --rm`. Only that short-lived container gets the owner database password. The long-running `api` service never gets it. No brief is needed yet; the planner writes `docs/tasks/AIAD-310.md` when the item is planned into a sprint.

Requirements: REQ-080 · Sprint: not planned

## Areas likely touched
- `deploy/deploy.sh`, `deploy/compose.yaml`, `deploy/.env.example`, `deploy/tests/`
- `backend/src/aiad/cli.py` (management set per tenant), `eval/` (management cases per tenant)
- `docs/architecture.md` §3.3 (database roles: the owner password is used outside migrations by the one-off eval service)
- ADR-003 amendment (the owner password used outside migrations): `project/decisions/` is a Tech Lead merge path, so a separate PR that the Tech Lead merges first

## Acceptance checks
- Given each live, non-eval tenant on Staging, when the Staging deploy runs, then the management set runs for that tenant and the deploy fails if any tenant scores below the ADR-013 threshold (REQ-080).
- Given the Staging deploy, when the management set runs, then it runs in a one-off `docker compose run --rm` eval service started by `deploy/deploy.sh`; only that container gets `AIAD_OWNER_DB_PASSWORD`, and the `api` service (and every other long-running service) does not.

## Dependencies
- AIAD-174

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the per-tenant Staging part of REQ-080 that AIAD-174 deferred. Needs a brief after the owner-password decision.
- 2026-12-04 (planner): risk:medium -> risk:high (PR #206 review): it touches deploy/ and decides which container holds the BYPASSRLS owner password.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: on Staging, deploy.sh starts a one-off docker compose run --rm eval service; only that short-lived container gets the owner DB password, never the long-running api. No brief needed now.
