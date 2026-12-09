---
key: AIAD-207
type: task
title: Add the fair-share limiter for the provider tokens-per-minute budget
status: done
parent: AIAD-93
labels:
  - backend
  - risk:medium
  - sprint-3
estimate: S
rank: 3170
---
## Goal
A limiter in the `api` process gives each active tenant at least 1/n of `AI_PROVIDER_TPM_LIMIT` under contention and returns 429 to a tenant over its share; idle share is lent to busy tenants.

Brief: [docs/tasks/AIAD-207.md](../../tasks/AIAD-207.md) · Requirements: REQ-081 · Sprint: 3 · Branch: `feat/AIAD-207-ai-fair-share-limiter`

## Areas likely touched
- `backend/src/aiad/agent/fair_share.py`
- `backend/tests/agent/test_fair_share.py`

## Acceptance checks
- Given 3 tenants at full load in a simulation, when 1,000 requests run, then each gets at least 1/3 of the grants (REQ-081).

## Dependencies
- AIAD-169

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review (PR #347)
- 2026-12-09 (backend-engineer): Follow-up AIAD-449 wires the limiter into the chat entry (Settings field, acquire before each provider call, 429 with Retry-After). REQ-081 is met in the running system only after AIAD-449.
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): Limiter rule: a grant only inside the tenant share (limit / active tenants) and inside the provider limit; only the share of fully idle tenants (no request in 60 s) is lent; 1/n in REQ-081 is a share of tokens, not of requests. The wiring (429, AI_PROVIDER_TPM_LIMIT) moved to AIAD-449, and REQ-081 stays open until AIAD-449 merges. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #347); Tech Lead check: confirm the idle-share rule and the token reading of 1/n.
