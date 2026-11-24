---
key: AIAD-120
type: task
title: Build the tenant isolation test suite (schema, isolation, pool, settings,
  grant and policy tests)
status: done
parent: AIAD-78
labels:
  - qa
  - risk:high
  - sprint-1
estimate: M
rank: 1170
---
## Goal
One pytest suite proves isolation: it reads every table of `raw`, `core`, `curated`, `app`, `agent` from `information_schema`, queries each as a user of each tenant (3 tenants + `eval`) and expects 0 foreign rows; plus the schema, pool, settings, grant and policy tests of architecture §3.4.

Brief: [docs/tasks/AIAD-120.md](../../tasks/AIAD-120.md) · Requirements: REQ-066, REQ-067, REQ-016, REQ-085, REQ-055 · Sprint: 1 · Branch: `test/AIAD-120-tenant-isolation-suite`

## Areas likely touched
- `backend/tests/isolation/test_isolation.py`, `test_schema.py`, `test_grants.py`, `test_policies.py`
- `backend/tests/isolation/conftest.py` (seeds every tenant with the synthetic generator)
- `.github/workflows/ci.yml` (run the suite on every PR; it is part of `build-test`)

## Acceptance checks
- Given users of each tenant, when the suite runs, then no query returns a row of another tenant (REQ-066).
- Given `aiad_ai`, when the grant test lists its privileges, then it has SELECT on `curated` only (REQ-067).
- Given `pg_policies`, when the policy test runs, then no worker policy uses `FOR ALL`.

## Dependencies
- AIAD-119
- AIAD-118

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (orchestrator): 2026-11-24 Tech Lead: PR size (about 735 changed lines, almost all test code) accepted as one PR; do not split.
- 2026-11-24 (orchestrator): 2026-11-24 review note (finding 3): the row check covers only tables the synthetic generator fills, and the policy text check only looks for app.tenant_id. Every task that adds a tenant_id table must also extend the synthetic generator so the isolation suite row-checks it.
- 2026-11-24 (orchestrator): ready -> done
