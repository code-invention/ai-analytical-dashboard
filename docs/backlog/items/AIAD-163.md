---
key: AIAD-163
type: task
title: Add the get_metric agent tool with definition version and freshness
status: done
parent: AIAD-49
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 2130
---
## Goal
`get_metric(metric, dimensions, period, filters)` reuses the query compiler under `SET LOCAL ROLE aiad_ai` and returns rows, the definition version and status, and freshness per source.

Brief: [docs/tasks/AIAD-163.md](../../tasks/AIAD-163.md) · Requirements: REQ-037, REQ-036, REQ-019 · Sprint: 2 · Branch: `feat/AIAD-163-tool-get-metric`

## Areas likely touched
- `backend/src/aiad/agent/tools/get_metric.py`
- `backend/tests/agent/tools/test_get_metric.py`

## Acceptance checks
- Given a metric question, when the tool runs, then the result carries the definition version and freshness (REQ-036).
- Given a user of tenant A, when the tool runs, then only tenant A rows return (REQ-037).

## Dependencies
- AIAD-161
- AIAD-147

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/168
- 2026-12-02 (orchestrator): in_review -> done
