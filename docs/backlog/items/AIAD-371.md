---
key: AIAD-371
type: task
title: List the Notion databases of the TeamOS access and resolve a pasted Notion link
status: done
parent: AIAD-356
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 320
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/288
---
## Goal
An Admin chooses the TeamOS projects database from a list of the databases that the stored access can read, or by a pasted Notion link, and never types an ID.

Brief: [docs/tasks/AIAD-371.md](../../tasks/AIAD-371.md) · Requirements: REQ-091, REQ-005, REQ-067, REQ-057 · Risk: risk:medium · Estimate: M · Sprint: 2 (rank 320) · Branch: `feat/AIAD-371-teamos-database-list` · Approx. lines: 340 · Tokens: ≈1M

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/connectors/teamos/connector.py`
- `backend/src/aiad/admin/access_messages.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given three databases, then the list is sorted by title with the parent titles (REQ-091).
- Given no database, then the list is empty and `truncated` is false (REQ-091).
- Given a database view link with `?v=`, then resolve returns the database ID and title; given a page link, then 422 `not_a_database`; given another host or plain text, then 422 `not_notion_link`; given an unreadable database, then 422 `not_readable` (REQ-091).
- Given a database under an excluded page (REQ-057), or with an ancestor that cannot be read, then the list skips it and no response or log holds its title or ID; a link to it gives 422 `excluded_page` without the title.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_teamos_databases.py`

## Dependencies
- AIAD-349
- AIAD-368

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
