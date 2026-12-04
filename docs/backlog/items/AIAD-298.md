---
key: AIAD-298
type: task
title: Emit metric, definition version and draft flag in the agent sources event
status: done
parent: AIAD-48
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 2410
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/202
---
## Goal
The `sources` event of every answer that used `get_metric` lists each metric as `{key, version, draft}`, so the Sources panel shows the metric, its definition version and the draft label (REQ-036). Today `sources.metrics` is always `[]`: `_Collector.finished` (`backend/src/aiad/agent/stream.py:59`) keeps `metric` only if it is a dict, but `get_metric` (`backend/src/aiad/agent/tools/get_metric.py:104`) returns `metric` as a string with the keys `definitionVersion` and `draftDefinition`. The fake dict-shaped tool in `backend/tests/agent/test_stream.py:23` hides this.

Brief: [docs/tasks/AIAD-298.md](../../tasks/AIAD-298.md) · Requirements: REQ-036 · Sprint: 2 · Branch: `fix/AIAD-298-sources-metric-contract`

## Areas likely touched
- `backend/src/aiad/agent/stream.py` (`_Collector.finished`)
- `backend/tests/agent/test_stream.py`

## Acceptance checks
- Given an answer that used the real `get_metric` tool output, when the stream ends, then `sources.metrics` holds `{"key", "version", "draft"}` for that metric (REQ-036).
- Given a metric with a draft definition, when it is in `sources`, then `draft` is `true`.

## Dependencies
- AIAD-163
- AIAD-171

## Log
- 2026-12-03 (planner): created (sprint-2 review 2026-12-03 of AIAD-171, PR #187)
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03: ready -> in_progress
- 2026-12-03: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
