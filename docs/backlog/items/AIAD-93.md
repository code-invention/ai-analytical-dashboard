---
key: AIAD-93
type: story
title: REQ-081 Enforce per-tenant AI caps and fair provider share
status: backlog
parent: AIAD-12
labels:
  - ai
  - backend
---
As an Admin, I want each tenant to stay inside its monthly AI cap and to get a fair share of the provider's rate limit, so that one tenant cannot use up the budget or the capacity of the others.

**Requirement:** Monthly token and cost caps per tenant come from the audit log. When two or more tenants use the AI at the same time, each gets a fair share of the provider limit.

**Target:** Usage never exceeds a tenant cap by more than the requests already in progress. Under contention, each active tenant gets at least 1/n of the provider rate limit (n = active tenants; proposed, OQ-17).

## Acceptance criteria
- Given a tenant at its cap, when a user asks a new question, then AIAD sends no request to the provider.
- Given n active tenants at full load, when the load test runs, then each tenant gets at least 1/n of the provider requests.

## Notes
- Requirement: REQ-081 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, A.2.

## Definition of done
Tests tagged [REQ-081], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
