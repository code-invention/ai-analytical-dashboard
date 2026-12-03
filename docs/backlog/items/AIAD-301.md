---
key: AIAD-301
type: task
title: "Compose the AI agent at runtime: shared builder for the API lifespan and
  the CLI"
status: done
parent: AIAD-47
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 1305
---
## Goal
One shared builder (`agent/compose.py`) composes the LangGraph agent from `Settings`: model client from the provider secret through a `ProviderChatModel` adapter, the Postgres checkpointer, the cap guard, the audit callback and the tools get_metric, run_curated_sql, search_knowledge and resolve_entity. A marker line shows where AIAD-304 adds the live lookups; propose_widget comes with AIAD-302. The API lifespan sets `app.state.chat_turns` with it (503 stays when `AI_PROVIDER` is unset), and the CLI can call it for `aiad eval`.

Brief: [docs/tasks/AIAD-301.md](../../tasks/AIAD-301.md) · Requirements: REQ-035, REQ-060 · Sprint: 2 · Branch: `feat/AIAD-301-agent-composition-root` · One PR, about 450 changed lines at most

## Areas likely touched
- `backend/src/aiad/agent/compose.py`, `backend/src/aiad/agent/chat_model.py`, `backend/src/aiad/main.py`
- `backend/tests/api/test_chat_wiring.py`, `backend/tests/agent/test_chat_model.py`

## Acceptance checks
- Given `AI_PROVIDER` is set and a fake `ModelProvider`, when a Management user posts a message, then the SSE stream has `token` events before `done` and the audit row carries the fake token counts (REQ-035, REQ-060).
- Given `AI_PROVIDER` is unset, when a message is posted, then the API answers 503 (REQ-035).
- Given the tenant is at its cap, when the turn runs, then the model gets no call (REQ-060).
- Given a turn, then the tool set is exactly get_metric, run_curated_sql, search_knowledge, resolve_entity.

## Dependencies

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): backlog -> ready
- 2026-12-03 (planner): Requested by the Tech Lead on 2026-12-03. The chat message body has no dashboardId, so API turns run without propose_widget; follow-up AIAD-302 adds dashboardId (API, OpenAPI, chat panel) and binds propose_widget in this builder.
- 2026-12-03 (planner): Tech Lead 2026-12-03: live-lookup credentials through a SECURITY DEFINER function (migration planned as 0034 at that time; see the split entry for the final number), not the worker DB password; no deploy/ change. Brief updated.
- 2026-12-03 (planner): Tech Lead decision 2026-12-03: AIAD-301 is split upfront into two PRs under the same key, each under about 450 changed lines. PR A feat/AIAD-301-agent-composition-root (chat_model, compose, main.py lifespan, SSE/503/cap/tool-set tests; no live lookups). PR B feat/AIAD-301-agent-source-credential (migration 0033_agent_credential_function, down_revision 0032; make_agent_open_connector; source adapter; live-lookup wiring incl. MOCO/HubSpot; credential and live-lookup tests; Tech Lead check line); opens after PR A merges. Estimate M -> L. The item moves to done only when PR B merges. PR #194 (AIAD-172) renumbers its migration to 0034 (down_revision 0033).
- 2026-12-03 (planner): Tech Lead decision 2026-12-03: part B (credential function migration 0033, make_agent_open_connector, source adapter, live-lookup wiring incl. MOCO/HubSpot, credential and live-lookup tests, Tech Lead check line) is split into AIAD-304 (branch feat/AIAD-301-agent-source-credential). AIAD-301 is one PR again (PR A scope, about 450 lines, estimate L -> M); this replaces the two-PR entry above. REQ-039, REQ-040, REQ-070 move to AIAD-304. Merge order: AIAD-301, AIAD-304, then #194.
- 2026-12-03 (planner): Size exception: Tech Lead 2026-12-03 accepted about 450 changed lines for this one PR (estimate M; the estimate-task skill caps M under 400). Status not changed here: PR #197 moves it.
- 2026-12-03 (backend-engineer): Tech Lead 2026-12-03: eval turns use an in-memory saver; no eval thread goes into agent.checkpoints (checkpointer_factory seam).
- 2026-12-03 (backend-engineer): Split: part A (agent composition root, PR #197) and part B (live lookups, credential function, AIAD-304, PR #198). Keep AIAD-301 out of done until part B merges. Follow-up: embedding tokens and cost are not audited yet (REQ-060).
- 2026-12-03 (orchestrator): ready -> done
- 2026-12-03 (orchestrator): PR #197 APPROVE on 2b06a35, CI green. Tech Lead checks accepted by the Tech Lead's standing rule (2026-12-03, AIAD-306): no comment needed.
