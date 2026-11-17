---
key: AIAD-243
type: task
title: Set X-Request-ID from nginx on the API locations
status: backlog
parent: AIAD-82
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
---
## Goal
The `web` container sets the request ID. Nginx replaces any client-supplied `X-Request-ID` header with its own `$request_id`. The API then logs an ID that the client cannot choose. Follow-up of AIAD-121 (REQ-070).

Brief: [docs/tasks/AIAD-243.md](../../tasks/AIAD-243.md) · Requirements: REQ-070 · Sprint: 1 · Branch: `fix/AIAD-243-nginx-request-id`

## Areas likely touched
- `frontend/nginx.conf`

## Acceptance checks
- Given a request with a client `X-Request-ID` header, when it passes the API locations, then the API receives the nginx `$request_id` value and not the client value.
- Given a request without the header, then the API receives the nginx `$request_id` value.

## Dependencies
- AIAD-121

## Log
- 2026-11-17 (orchestrator): created
