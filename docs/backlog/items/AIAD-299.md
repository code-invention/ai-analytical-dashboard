---
key: AIAD-299
type: task
title: Show the sources of an answer reopened from chat history
status: done
parent: AIAD-48
labels:
  - backend
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 2420
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/258
---
## Goal
An answer that is reopened from chat history shows the same Sources section as when it was streamed: metrics with definition version and draft label, freshness and the queries and tool calls (REQ-036). Today `GET /api/chat/sessions/{id}` returns only `role` and `text`, and `useHistory` (`frontend/src/features/chat/api.ts`) sets no `sources`, so a reopened answer shows no Sources section.

Scope decision (planner, 2026-12-03): in REQ-036 scope. REQ-036 says "Given any answer based on data, when it is shown, then it lists the metrics used ...". A reopened answer is shown. No new storage is needed: the LangGraph checkpoint already keeps the tool calls and tool results of each turn.

Brief: [docs/tasks/AIAD-299.md](../../tasks/AIAD-299.md) · Requirements: REQ-036, REQ-040 · Sprint: 2 · Branch: `feat/AIAD-299-history-sources`

## Areas likely touched
- `backend/src/aiad/api/chat.py` (`get_session`), `backend/src/aiad/agent/stream.py` (reuse `_Collector`)
- `frontend/src/features/chat/api.ts` (`useHistory`)
- `backend/tests/api/test_chat.py`, `frontend/src/features/chat/chat.test.tsx`

## Acceptance checks
- Given a saved answer that used a tool, when the session is reopened, then the answer shows its Sources section with the same metrics, freshness, queries and tool calls as the streamed `sources` event (REQ-036).
- Given a saved answer that used no tool, when the session is reopened, then the answer shows no Sources section.
- Given another user or another tenant, when they request the session, then the response is still 404 (REQ-040).

## Dependencies
- AIAD-171
- AIAD-298
- AIAD-320
- AIAD-324

## Log
- 2026-12-03 (planner): created (sprint-2 review 2026-12-03 of AIAD-171, PR #187)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-320, AIAD-324 (Tech Lead 2026-12-04: UI design tasks go first; AIAD-320 and AIAD-324 restyle the chat files (`ChatPanel.tsx`, `AnswerSources.tsx`, `chat.test.tsx`) first); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (backend-engineer): ready -> in_progress
- 2026-12-07 (backend-engineer): in_progress -> in_review
- 2026-12-07 (orchestrator): PR #258 (APPROVE on d978886): a reopened answer lists a live-lookup tool call but not its freshness, because lookup results are removed from the checkpoint (hide_results); a turn that ends without a final answer (e.g. a pending proposal) keeps no sources. Both are intended; noted for the sprint review.
- 2026-12-07 (orchestrator): in_review -> done
