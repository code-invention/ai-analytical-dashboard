---
key: AIAD-449
type: task
title: Wire the fair-share limiter into the chat entry and return 429 with Retry-After
status: done
parent: AIAD-93
labels:
  - backend
  - sprint-3
  - risk:medium
estimate: S
rank: 3171
pr: "366"
---
## Goal
A `FairShareLimiter` in the `api` process guards each provider call of a chat turn: a tenant over its fair share gets HTTP 429 with a `Retry-After` header, and `AI_PROVIDER_TPM_LIMIT` turns the limiter on.

Brief: [docs/tasks/AIAD-449.md](../../tasks/AIAD-449.md) · Requirements: REQ-081 · Sprint: 3 · Branch: `feat/AIAD-449-wire-fair-share-limiter`

## Areas likely touched
- `backend/src/aiad/config.py`
- `backend/src/aiad/agent/` (call site before each provider call)
- `backend/src/aiad/api/` (the chat route and the 429 mapping)
- `backend/tests/` (API tests with REQ-081 in their names)
- `docs/architecture.md` (§12), `docs/api/openapi.yaml`, `deploy/.env.example` (if it needs a comment)

## Acceptance checks
- Given `AI_PROVIDER_TPM_LIMIT` is not set, when a chat turn runs, then the limiter is off and no request is refused (REQ-081).
- Given two tenants under contention through the API, when one tenant is over its share, then it gets 429 with a `Retry-After` header and the standard error body, and the other tenant is served (REQ-081).

## Dependencies
- AIAD-207

## Log
- 2026-12-09 (backend-engineer): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #366
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): one PR of about 665 changed lines (about 230 of production code), above the 400-line target; the brief's split rule is not applied. The non-blocking findings 1, 2, 4 and 5 of the review of PR #366 (APPROVE on 82b6b8e3) go to a follow-up item.
