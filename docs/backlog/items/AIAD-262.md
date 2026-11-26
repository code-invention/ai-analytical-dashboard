---
key: AIAD-262
type: task
title: Drop app.excluded_page.title and tighten the excluded-pages request schema
status: done
parent: AIAD-69
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1325
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/107
---
## Goal
Decision of the delivery lead (delegated by the Tech Lead), 2026-11-25, from the PR #100 re-review (finding 1: PII; finding 3: OpenAPI). REQ-077 says that AIAD never stores excluded TeamOS pages, HR pages included. An HR page title (for example a review with the name of a person) is HR content. The page ID is enough to manage the list: an Admin opens the page in Notion to see what it is. After this task, `app.excluded_page` has no `title` column, and the API, the import command and the OpenAPI spec accept and return the page ID only.

Brief: [docs/tasks/AIAD-262.md](../../tasks/AIAD-262.md) · Requirements: REQ-077, REQ-057 · Sprint: 1 · Branch: `fix/AIAD-262-drop-excluded-page-title`

## Areas likely touched
- `backend/migrations/versions/0016_drop_excluded_page_title.py` (new; the number is a placeholder)
- `backend/src/aiad/admin/excluded_pages.py`, `backend/src/aiad/cli.py`
- `backend/tests/admin/test_excluded_pages.py`, a downgrade test
- `docs/api/openapi.yaml`, `docs/tasks/AIAD-222.md`

## Acceptance checks
- After `alembic upgrade head`, `app.excluded_page` has no `title` column. The downgrade adds it again (nullable, same CHECK as 0013).
- `GET` returns `pageId` and `addedAt` only. A `POST` body with `title` (or any other unknown field) gets 422.
- `aiad excluded-pages import` reads one page ID per line. A line with text after the page ID is rejected with its line number, and nothing is written.
- `docs/api/openapi.yaml` has no `title` for the excluded pages, and the POST request body schema has `additionalProperties: false`.

## Dependencies
- AIAD-135

## Log
- 2026-11-25 (planner): created
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26: ready -> in_progress
- 2026-11-26 (orchestrator): in_progress -> in_review
- 2026-11-26 (orchestrator): in_review -> done
