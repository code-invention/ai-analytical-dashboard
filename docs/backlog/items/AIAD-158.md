---
key: AIAD-158
type: task
title: Build hybrid knowledge search on v_knowledge_chunk with filters
status: done
parent: AIAD-34
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2080
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/142
---
## Goal
`curated.v_knowledge_chunk` and `knowledge.search(query, filters)` combine pgvector cosine and `ts_rank` full text by reciprocal rank fusion, filter by client, source and date, and return chunk text, source link and date, under the `aiad_ai` role and the user's RLS settings.

Brief: [docs/tasks/AIAD-158.md](../../tasks/AIAD-158.md) · Requirements: REQ-022, REQ-066 · Sprint: 2 · Branch: `feat/AIAD-158-hybrid-knowledge-search`

## Areas likely touched
- `backend/migrations/versions/0016_v_knowledge_chunk.py`
- `backend/src/aiad/knowledge/search.py`
- `backend/tests/knowledge/test_search.py`

## Acceptance checks
- Given a keyword-only match and a meaning-only match, when searched, then both appear in the top results (REQ-022).
- Given filters, when searched, then only matching chunks return.
- Given a user of tenant A, when searched, then no chunk of tenant B returns.

## Dependencies
- AIAD-145

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-19 (backend-engineer): From AIAD-118 review: the HNSW index on core.document_chunk.embedding spans all tenants, and RLS filters after the vector search, so results can be too few. Set hnsw.iterative_scan or test recall with three tenants in this task.
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
