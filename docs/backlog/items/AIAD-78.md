---
key: AIAD-78
type: story
title: REQ-066 Isolate tenants with row-level security
status: backlog
parent: AIAD-12
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want every query to stay inside my company's tenant, so that the other companies never see our data.

**Requirement:** Postgres row-level security filters every table by `tenant_id`. Each transaction sets the user and tenant with `SET LOCAL`, so the rules apply to every query, including AI queries.

**Target:** 0 rows of another tenant in an automated isolation test that queries every `core`, `curated` and `app` table and every data API endpoint as a user of each tenant. 0 pooled connections keep a tenant context after a transaction.

## Acceptance criteria
- Given users of each tenant (Code Invention, EW-Tec, futurebrains), when the isolation test suite runs, then no query returns a row of another tenant.
- Given a database connection that returns to the pool, when the next transaction starts without `SET LOCAL`, then row-level security returns no rows.

## Notes
- Requirement: REQ-066 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, A.2, 10 SC1.

## Definition of done
Tests tagged [REQ-066], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
