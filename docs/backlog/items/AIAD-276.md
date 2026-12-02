---
key: AIAD-276
type: task
title: Wire the outbox and the index.update handler so TeamOS pages are indexed
  from real syncs
status: done
parent: AIAD-20
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/146
---
## Goal
A TeamOS sync that inserts or changes a `core.document` row publishes an outbox event in the same transaction; the dispatcher runs and routes the event only to the `index.update` handler, which the worker registers with the AI provider and a per-tenant TeamOS page fetcher; the chunks of the page are in `core.document_chunk`. A finished MOCO run queues `aggregate.refresh`.

Brief: [docs/tasks/AIAD-276.md](../../tasks/AIAD-276.md) · Requirements: REQ-021, REQ-057, REQ-011, REQ-077 · Sprint: 2 · Branch: `feat/AIAD-276-outbox-index-wiring`

## Areas likely touched
- `backend/src/aiad/sync/outbox.py` (route filter by source and entity), `sync/hooks.py`
- `backend/src/aiad/connectors/teamos/core_mapping.py` (from AIAD-274 Part A: publish the event)
- `backend/src/aiad/knowledge/index_job.py` (per-tenant fetcher), `backend/src/aiad/worker.py`
- `backend/tests/sync/test_outbox.py`, `backend/tests/knowledge/test_index.py`, `backend/tests/sync/test_worker.py`

## Acceptance checks
- Given a TeamOS sync page with a new or changed document, when the page is written, then one outbox event exists, and after the dispatcher and the worker run, the page has chunks in `core.document_chunk` (REQ-021).
- Given the same document unchanged in a later sync, when the page is written, then no new event is published and nothing is embedded again.
- Given an excluded page, when its event is handled, then it has no chunks and no request for its text is sent (REQ-057).
- Given the worker registry, when the scheduler starts, then the outbox dispatch job runs.
- Given a successful MOCO run, when it ends, then one `aggregate.refresh` job is queued for the tenant.

## Dependencies
- AIAD-274
- AIAD-270
- AIAD-145
- AIAD-129

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (backend-engineer): AI token metering of embeddings is not covered by this task or by a known task. The index job calls the provider's embed but records no usage. Open a task if the cap should count index tokens (out of scope here).
- 2026-12-02 (backend-engineer): Tech Lead accepted the PR size (+524/-25, over the 400 target) on 2026-12-02.
- 2026-12-02: in_review -> done
