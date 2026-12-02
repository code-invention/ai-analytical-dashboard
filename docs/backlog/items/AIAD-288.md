---
key: AIAD-288
type: task
title: Re-index a TeamOS page when it is un-excluded after a reconcile deleted
  its data
status: backlog
parent: AIAD-69
labels:
  - backend
  - risk:high
---
## Goal
When an Admin removes a page from the TeamOS excluded-pages list (`DELETE /api/admin/teamos/excluded-pages/{pageId}`, `remove_excluded_page` in `backend/src/aiad/admin/excluded_pages.py`), the page comes back into `raw`, `core.document` and the index. Today nothing queues work on un-exclude. After the nightly reconcile (AIAD-154) deleted the page's data, an incremental run does not fetch it again while the page is unchanged (high-water mark, AIAD-269), so the page stays missing. Proposed: in the same transaction as the delete, queue the page's re-fetch and its index update (`enqueue_reindex` in `backend/src/aiad/knowledge/index_job.py` covers only pages that are still stored, so it alone is not enough). From the PR #152 review follow-ups. No brief yet.

## Areas likely touched
- `backend/src/aiad/admin/excluded_pages.py`, `backend/src/aiad/knowledge/index_job.py`, the TeamOS connector or sync job for a single-page fetch
- `backend/tests/admin/`, `backend/tests/knowledge/`

## Acceptance checks
- Given a page that the reconcile purged and that an Admin un-excludes, when the queued jobs run, then the page is in `raw`, `core.document` and `core.document_chunk` again (REQ-057, REQ-021).
- Given an un-exclude of a page that was never purged, when the jobs run, then no duplicate row or chunk exists.

## Dependencies
- AIAD-154
- AIAD-145

## Log
- 2026-12-02 (planner): created
