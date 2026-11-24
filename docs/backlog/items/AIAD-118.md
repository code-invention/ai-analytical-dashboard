---
key: AIAD-118
type: task
title: Create raw.record and core tables for deals, issues, sprints, documents,
  chunks, datasets and links with RLS
status: done
parent: AIAD-28
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1150
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/59
---
## Goal
`raw.record` (source, entity, source_id, payload JSONB, payload_hash, synced_at; unique (tenant, source, entity, source_id)) and `core.company`, `deal`, `issue`, `sprint`, `issue_status_change`, `document`, `document_chunk` (`vector(1536)`, `tsvector`, client/project/source/date tags, HNSW + GIN indexes), `dataset`, `dataset_row`, `source_ref`, `link_suggestion` exist with the standard policies.

Brief: [docs/tasks/AIAD-118.md](../../tasks/AIAD-118.md) · Requirements: REQ-016, REQ-021, REQ-066, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-118-core-tables-crm-issues-docs`

## Areas likely touched
- `backend/migrations/versions/0004_core_crm_issues_docs.py`
- `backend/src/aiad/model/core.py`, `backend/src/aiad/model/raw.py`
- `backend/tests/db/test_core2_policies.py`

## Acceptance checks
- Given each new table, when the schema test runs, then it has `tenant_id NOT NULL` and `relforcerowsecurity = true` (REQ-016).

## Dependencies
- AIAD-117

## Log
- 2026-11-10 (planner): created
- 2026-11-18 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-19 (backend-engineer): ready -> in_progress
- 2026-11-19 (orchestrator): in_progress -> in_review
- 2026-11-19 (orchestrator): Tech Lead decision 2026-11-19: a superuser creates the pgvector extension (deploy/db-init/01-roles.sh), not aiad_owner. The Tech Lead runs CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public; as superuser on Dev and Staging before the merge (deploy/README.md step 8).
- 2026-11-19 (tech-lead): IT Operations created the pgvector extension on Dev (vector 0.8.7, schema public). Staging has no database yet. The first Staging start runs the updated deploy/db-init/01-roles.sh, which creates the extension, if IT Operations copies it to /opt/stacks/aiad-staging/db-init/ before that deploy (AIAD-112).
- 2026-11-23 (orchestrator): in_review -> done
