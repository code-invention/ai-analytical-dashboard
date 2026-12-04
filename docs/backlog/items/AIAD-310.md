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
The Staging deploy runs the management evaluation set (`aiad eval --set management`) for each onboarded tenant and fails the deploy when a tenant scores below the ADR-013 threshold. AIAD-174 deferred this part, so REQ-080 ("at least 90% ... for each tenant" on Staging) stays partial until this item is done.

Open point (from the AIAD-174 brief, Out of scope): `--set management` needs `AIAD_OWNER_DB_PASSWORD`. AIAD-174 keeps it out of the `api` service, because the api serves user requests and has egress. A design is needed before the brief, for example a one-off `docker compose run --rm` eval service that alone gets the owner password. The Orchestrator raises it with the Tech Lead; the planner writes `docs/tasks/AIAD-310.md` after that decision.

Requirements: REQ-080 · Sprint: not planned

## Areas likely touched
- `deploy/deploy.sh`, `deploy/compose.yaml`, `deploy/.env.example`, `deploy/tests/`
- `backend/src/aiad/cli.py` (management set per tenant), `eval/` (management cases per tenant)

## Acceptance checks
- Given each onboarded tenant on Staging, when the Staging deploy runs, then the management set runs for that tenant and the deploy fails if any tenant scores below the ADR-013 threshold (REQ-080).
- Given the owner password, when the eval runs, then only the eval container has it, not the `api` service.

## Dependencies
- AIAD-174

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the per-tenant Staging part of REQ-080 that AIAD-174 deferred. Needs a brief after the owner-password decision.
- 2026-12-04 (planner): risk:medium -> risk:high (PR #206 review): it touches deploy/ and decides which container holds the BYPASSRLS owner password.
