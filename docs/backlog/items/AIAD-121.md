---
key: AIAD-121
type: task
title: Add structured JSON logging with request IDs and a redaction filter
status: done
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
- 2026-11-17 (orchestrator): in_progress -> in_review

## Notes
- Follow-up, nginx request ID: [AIAD-243](AIAD-243.md).
- Follow-up, worker, jobs and audit request ID: [AIAD-244](AIAD-244.md).
- 2026-11-17 (orchestrator): Tech Lead accepts the scope split (worker, jobs and audit request ID move to AIAD-244) and the PR size over 400 lines (PR #46 review).
- 2026-11-17 (orchestrator): in_review -> done
- 2026-11-17 (orchestrator): Merged as PR #46 (ec3a96f). Remaining minor review findings move to AIAD-245.
