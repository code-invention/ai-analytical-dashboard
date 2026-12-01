---
key: AIAD-147
type: task
title: Compile widget queries to SQL on curated views with allowlists, batching
  and ETag
status: done
parent: AIAD-36
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1440
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/125
---
## Goal
`POST /api/query` takes a batch of widget queries, compiles each to parameterised SQL on `curated` only (allowlisted metrics, dimensions, filters, date and client filters), runs them under the user's RLS context, and returns rows plus freshness and metric definition version, with an ETag keyed by tenant, spec and last sync time.

Brief: [docs/tasks/AIAD-147.md](../../tasks/AIAD-147.md) · Requirements: REQ-024, REQ-027, REQ-071, REQ-036 · Sprint: 1 · Branch: `feat/AIAD-147-query-compiler`

## Areas likely touched
- `backend/src/aiad/metrics/compiler.py`, `backend/src/aiad/api/query.py`
- `backend/tests/metrics/test_compiler.py`

## Acceptance checks
- Given a spec with an unknown dimension or metric, when compiled, then AIAD returns 422.
- Given a date range and client filter, when the batch runs, then each query applies them where the dimension exists and flags `filter_not_applicable` otherwise (REQ-027).
- Given an unchanged last sync time, when the same request repeats with `If-None-Match`, then AIAD returns 304.

## Dependencies
- AIAD-146
- AIAD-140
- AIAD-142

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high: personal data (AIAD-230, PR #6 review)
- 2026-11-26 (orchestrator): From AIAD-142 (PR #106 review): the query API must return the definition status (REQ-019); aiad_ai has no grant on app.metric_definition. See the note in docs/tasks/AIAD-147.md.
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-147.md.
- 2026-11-30 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
