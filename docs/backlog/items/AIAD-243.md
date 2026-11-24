---
key: AIAD-243
type: task
title: Set X-Request-ID from nginx on the API locations
status: done
parent: AIAD-82
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/81
---
## Goal
The `web` container sets the request ID. Nginx replaces any client-supplied `X-Request-ID` header with its own `$request_id`. The API then logs an ID that the client cannot choose. Follow-up of AIAD-121 (REQ-070).

Brief: [docs/tasks/AIAD-243.md](../../tasks/AIAD-243.md) · Requirements: REQ-070 · Sprint: 1 · Branch: `fix/AIAD-243-nginx-request-id`

## Areas likely touched
- `frontend/nginx.conf`
- `frontend/e2e/skeleton.spec.ts` (new tests before the burst test from AIAD-242)

## Acceptance checks
- Given a request with a client `X-Request-ID` header, when it passes the API locations, then the API receives the nginx `$request_id` value and not the client value.
- Given a request with a valid 32-hex client `X-Request-ID`, then the response ID is a different 32-hex value.
- Given a request without the header, then the API receives the nginx `$request_id` value.

## Dependencies
- AIAD-121
- AIAD-242

## Log
- 2026-11-17 (orchestrator): created
- 2026-11-18 (planner): PR #53 review, findings 2 and 3: dependency AIAD-242 added (deploy/compose.e2e.yaml and the Compose E2E CI job); local-override fallback removed; new tests sit before the burst test (shared probe bucket); the /health check now sends a valid 32-hex client ID and expects a different ID.
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (orchestrator): ready -> in_review
- 2026-11-24 (orchestrator): in_review -> done
