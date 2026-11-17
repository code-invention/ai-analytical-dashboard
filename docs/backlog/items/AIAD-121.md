---
key: AIAD-121
type: task
title: Add structured JSON logging with request IDs and a redaction filter
status: in_review
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1180
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/46
---
## Goal
API and worker log JSON to stdout with structlog, carry `X-Request-ID` from `web` into jobs and audit entries, and a redaction processor drops secrets, tokens, names, emails, question text and record content.

Brief: [docs/tasks/AIAD-121.md](../../tasks/AIAD-121.md) · Requirements: REQ-070, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-121-structured-logging-redaction`

## Areas likely touched
- `backend/src/aiad/logging.py`
- `backend/src/aiad/main.py` (middleware)
- `backend/tests/test_logging.py`

## Acceptance checks
- Given a log call with `password`, `api_key`, `email` or `text` fields, when it is emitted, then the output contains none of the values (REQ-070).

## Dependencies
- AIAD-104

## Log
- 2026-11-10 (planner): created
- 2026-11-17: backlog -> in_progress

## Notes
- Out of scope, follow-up proposed (risk:high, nginx): `frontend/nginx.conf` passes a client-supplied `X-Request-ID` through. Add `proxy_set_header X-Request-ID $request_id;` on the API locations. The API accepts only `[A-Za-z0-9._-]{1,64}` meanwhile.
- Worker task (follow-up): the worker entrypoint must call `configure_logging` and `bind_request_id`; job and audit tasks must store the request ID (`get_request_id`) and re-bind it when they run.
- 2026-11-17 (orchestrator): in_progress -> in_review
