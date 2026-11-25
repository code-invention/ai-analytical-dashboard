---
key: AIAD-135
type: task
title: Add app.excluded_page and the Admin excluded-pages API with the initial
  list per tenant
status: done
parent: AIAD-69
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1320
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/100
---
## Goal
`GET/POST /api/admin/teamos/excluded-pages` and `DELETE …/{pageId}` maintain `app.excluded_page` per tenant; adding a page enqueues a reconciliation job for it; `aiad excluded-pages import <tenant> <file>` loads the initial HR list that management names (OQ-21).

Brief: [docs/tasks/AIAD-135.md](../../tasks/AIAD-135.md) · Requirements: REQ-057, REQ-005, REQ-021 · Sprint: 1 · Branch: `feat/AIAD-135-excluded-pages-api`

## Areas likely touched
- `backend/src/aiad/admin/excluded_pages.py`
- `backend/migrations/versions/0010_excluded_page.py`
- `backend/tests/admin/test_excluded_pages.py`

## Acceptance checks
- Given an Admin adds a page, when it is saved, then the TeamOS connector and the index skip it from the next run and a reconcile job is queued (REQ-057).
- Given a new tenant, when it is set up with the import command, then the list holds the named HR pages.

## Dependencies
- AIAD-125
- AIAD-127
- AIAD-128

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-25 (planner): ready -> backlog
- 2026-11-25 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-25 (backend-engineer): ready -> in_progress
- 2026-11-25 (orchestrator): in_progress -> in_review
- 2026-11-25 (orchestrator): in_review -> done
- 2026-11-25 (orchestrator): Decision 2026-11-25 (delivery lead, delegated by the Tech Lead), from the PR #100 re-review: drop app.excluded_page.title. REQ-077 says HR pages are never stored, and an HR page title (for example a review with a person's name) is HR content. The page ID is enough to manage the list; Admins open the page in Notion. The OpenAPI nit (additionalProperties: false on the request body) goes into the same task: AIAD-262.
