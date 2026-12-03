---
key: AIAD-171
type: task
title: Show metric, definition version, freshness and queries under every answer
status: done
parent: AIAD-48
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2210
---
## Goal
Each answer has an expandable "Sources" section from the `sources` event: metrics with definition version and draft label, last sync time per source (or dataset name and upload date), and the queries and tool calls.

Brief: [docs/tasks/AIAD-171.md](../../tasks/AIAD-171.md) · Requirements: REQ-036, REQ-049 · Sprint: 2 · Branch: `feat/AIAD-171-answer-sources-panel`

## Areas likely touched
- `frontend/src/features/chat/AnswerSources.tsx`, `AnswerSources.test.tsx`

## Acceptance checks
- Given an answer from data, when shown, then the sources list metrics with version, freshness and queries (REQ-036).
- Given a draft metric, when listed, then it says "draft definition".

## Dependencies
- AIAD-170

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03: ready -> in_review
- 2026-12-03 (orchestrator): in_review -> done
