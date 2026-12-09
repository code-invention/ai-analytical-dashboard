---
key: AIAD-413
type: task
title: Close the test and contract gaps of the Notion database list and link API
status: backlog
parent: AIAD-356
labels:
  - backend
  - risk:low
  - sprint-3
estimate: M
rank: 2911
---
## Goal
The Notion database list and link API have tests for each failure branch and for REQ-067. The OpenAPI text matches the responses, and the httpx logger writes no request line at INFO.

Brief: [docs/tasks/AIAD-413.md](../../tasks/AIAD-413.md) · Requirements: REQ-091, REQ-057, REQ-067, REQ-070 · Risk: risk:low · Estimate: M · Sprint: not planned (rank 2911) · Branch: `test/AIAD-413-notion-link-gaps` · Approx. lines: 250 · Tokens: ≈1.0M

Source: PR #288 review (head 4d99b1a), findings 1, 2, 3, 4 and 6, and open point 6.

## Areas likely touched
- `backend/tests/admin/test_teamos_databases.py`
- `backend/src/aiad/connectors/teamos/connector.py` (only if a test finds a defect)
- `backend/src/aiad/logging.py` and `backend/tests/test_logging.py`
- `docs/api/openapi.yaml` (TeamOS databases and resolve-link, about lines 1110-1180)

## Acceptance checks
- The resolve-link test asserts the `id` and the `title` (REQ-091).
- A test tagged REQ-067 proves that the list and the link calls send only GET requests and POST `/v1/search` to Notion.
- Tests cover a link to an excluded page ID itself (REQ-057), a non-database, trashed or archived object, a trashed or archived database in the list, and the generic 502.
- The OpenAPI text says that `parentTitle` is null (not left out); the resolve-link 422 is a `oneOf` of the link failure (with a `required` list) and `Problem`.
- `configure_logging` sets the `httpx` logger to WARNING, and a test proves it (REQ-070).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_teamos_databases.py tests/test_logging.py`

## Dependencies
- AIAD-409

## Log
- 2026-12-08 (planner): created
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning (docs/plan.md counted it in sprint 3); the Tech Lead decides
