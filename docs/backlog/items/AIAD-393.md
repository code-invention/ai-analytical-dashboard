---
key: AIAD-393
type: task
title: Connect HubSpot with OAuth as the AIAD service user (stage 3, deferred)
status: backlog
parent: AIAD-362
labels:
  - backend
  - frontend
  - risk:high
estimate: M
rank: 5040
---
## Goal
**Deferred (stage 3).** An Admin connects HubSpot by signing in as the AIAD service user of the tenant (OQ-52 a), with the same rules as Notion OAuth.

Brief: [docs/tasks/AIAD-393.md](../../tasks/AIAD-393.md) · Requirements: REQ-097, REQ-006, REQ-002, REQ-068 · Risk: risk:high · Estimate: M · Sprint: not planned (rank 5040) · Branch: `feat/AIAD-393-hubspot-oauth` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- See the brief.

## Acceptance checks
- The REQ-097 criteria for HubSpot pass with a fake HubSpot token endpoint.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_hubspot_oauth.py`

## Dependencies
- AIAD-391
- AIAD-384

## Log
- 2026-12-07 (planner): created
