---
key: AIAD-145
type: task
title: "Index TeamOS pages: chunk, embed and tag, with update and delete on change"
status: done
parent: AIAD-33
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1420
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/123
---
## Goal
An outbox-driven job fetches in-scope page text, chunks it, embeds it with `AI_EMBEDDING_MODEL` (`text-embedding-3-small`) and stores `core.document_chunk` with embedding, `tsvector` and client, project, source and date tags; a changed page replaces its chunks; a deleted or excluded page has no chunks.

Brief: [docs/tasks/AIAD-145.md](../../tasks/AIAD-145.md) · Requirements: REQ-021, REQ-057, REQ-009 · Sprint: 1 · Branch: `feat/AIAD-145-teamos-index-pipeline`

## Areas likely touched
- `backend/src/aiad/knowledge/chunking.py`, `knowledge/index_job.py`
- `backend/tests/knowledge/test_index.py`

## Acceptance checks
- Given an excluded page, when the index job runs, then no chunk of it exists (REQ-021, REQ-057).
- Given a page that changed, when the next sync ends, then only the current chunks exist.

## Dependencies
- AIAD-136
- AIAD-144
- AIAD-129
- AIAD-103

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
