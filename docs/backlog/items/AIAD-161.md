---
key: AIAD-161
type: task
title: "Build the LangGraph agent graph: guard, agent loop, answer, 30 s deadline"
status: done
parent: AIAD-47
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 2110
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/164
---
## Goal
One graph per question: `guard` → `agent` (ReAct loop, at most `AI_MAX_TOOL_CALLS` = 8) → `answer`, with the Postgres checkpointer, the audit callback, a 30 s deadline (`AI_ANSWER_TIMEOUT_SECONDS`) that ends with a clear stop message, a system prompt that answers in the question's language, says "not sure" when no tool result supports a number, and calls `get_metric` before `run_curated_sql`.

Brief: [docs/tasks/AIAD-161.md](../../tasks/AIAD-161.md) · Requirements: REQ-035, REQ-072, REQ-040, REQ-036 · Sprint: 2 · Branch: `feat/AIAD-161-agent-graph-skeleton`

## Areas likely touched
- `backend/src/aiad/agent/graph.py`, `agent/prompts.py`, `agent/state.py`
- `backend/tests/agent/test_graph.py`

## Acceptance checks
- Given a scripted fake model that loops, when the deadline passes, then the graph stops and returns the stop message (REQ-072).
- Given a restart between two turns, when the session continues, then the history is there (REQ-040).

## Dependencies
- AIAD-159
- AIAD-144
- AIAD-160

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
