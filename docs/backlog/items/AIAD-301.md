---
key: AIAD-301
type: task
title: "Compose the AI agent at runtime: shared builder for the API lifespan and
  the CLI"
status: ready
parent: AIAD-47
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 1305
---
## Goal
One shared builder (`agent/compose.py`) composes the LangGraph agent from `Settings`: model client from the provider secret through a `ProviderChatModel` adapter, the Postgres checkpointer, the cap guard, the audit callback and every merged tool (get_metric, run_curated_sql, search_knowledge, resolve_entity, Jira/TeamOS live lookups, propose_widget when a dashboard is known, MOCO/HubSpot once AIAD-167 merges). The API lifespan sets `app.state.chat_turns` with it (503 stays when `AI_PROVIDER` is unset), and the CLI can call it for `aiad eval`.

Brief: [docs/tasks/AIAD-301.md](../../tasks/AIAD-301.md) · Requirements: REQ-035, REQ-039, REQ-040, REQ-060, REQ-069, REQ-072, REQ-079, REQ-041 · Sprint: 2 · Branch: `feat/AIAD-301-agent-composition-root`

## Areas likely touched
- `backend/src/aiad/agent/compose.py`, `backend/src/aiad/agent/chat_model.py`, `backend/src/aiad/main.py`
- `deploy/compose.yaml` (worker DB password for the `api` service; Tech Lead check)
- `backend/tests/api/test_chat_wiring.py`, `backend/tests/agent/test_chat_model.py`

## Acceptance checks
- Given `AI_PROVIDER` is set and a fake `ModelProvider`, when a Management user posts a message, then the SSE stream has `token` events before `done` and the audit row carries the fake token counts (REQ-035, REQ-060).
- Given the fake model asks for a live lookup, when the turn ends, then the answer used the result and the checkpoint has none (REQ-039, REQ-040).
- Given `AI_PROVIDER` is unset, when a message is posted, then the API answers 503 (REQ-035).

## Dependencies

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): backlog -> ready
- 2026-12-03 (planner): Requested by the Tech Lead on 2026-12-03. Open point for the Orchestrator: the chat message body has no dashboardId, so API turns run without propose_widget until a task adds it (API and frontend).
