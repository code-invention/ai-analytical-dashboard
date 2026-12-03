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
estimate: L
rank: 1305
---
## Goal
One shared builder (`agent/compose.py`) composes the LangGraph agent from `Settings`: model client from the provider secret through a `ProviderChatModel` adapter, the Postgres checkpointer, the cap guard, the audit callback and every merged tool (get_metric, run_curated_sql, search_knowledge, resolve_entity, and the Jira/TeamOS/MOCO/HubSpot live lookups; propose_widget comes with AIAD-302). The API lifespan sets `app.state.chat_turns` with it (503 stays when `AI_PROVIDER` is unset), and the CLI can call it for `aiad eval`.

Brief: [docs/tasks/AIAD-301.md](../../tasks/AIAD-301.md) · Requirements: REQ-035, REQ-039, REQ-040, REQ-060, REQ-070 · Sprint: 2 · Estimate: L, split into two PRs under the same key, each under about 450 changed lines (Tech Lead 2026-12-03)

## Pull requests (one key, two PRs)
- PR A, branch `feat/AIAD-301-agent-composition-root` (about 400 lines): `agent/chat_model.py`, `agent/compose.py`, the `main.py` lifespan; the stack SSE test, the 503, cap and tool-set tests, the `ProviderChatModel` unit tests. No live lookups.
- PR B, branch `feat/AIAD-301-agent-source-credential` (about 300 lines): migration `0033_agent_credential_function.py` (`down_revision = "0032"`), `make_agent_open_connector`, the source adapter, the live-lookup wiring at the PR A marker (Jira, TeamOS, MOCO, HubSpot), the credential tests and the live-lookup wiring test. Carries the `Tech Lead check:` line. Opens after PR A merges.
- The item moves to `done` only when PR B merges.

## Areas likely touched
- PR A: `backend/src/aiad/agent/compose.py`, `backend/src/aiad/agent/chat_model.py`, `backend/src/aiad/main.py`, `backend/tests/api/test_chat_wiring.py`, `backend/tests/agent/test_chat_model.py`
- PR B: `backend/migrations/versions/0033_agent_credential_function.py` (SECURITY DEFINER `app.agent_source_credential`, one tenant-scoped source credential; Tech Lead check), `backend/src/aiad/sync/factories.py`, `backend/src/aiad/agent/compose.py`, `backend/tests/db/test_agent_credential.py`, `backend/tests/api/test_chat_live_lookup.py`

## Acceptance checks
- PR A: Given `AI_PROVIDER` is set and a fake `ModelProvider`, when a Management user posts a message, then the SSE stream has `token` events before `done` and the audit row carries the fake token counts (REQ-035, REQ-060).
- PR A: Given `AI_PROVIDER` is unset, when a message is posted, then the API answers 503 (REQ-035).
- PR B: Given the fake model asks for a live lookup, when the turn ends, then the answer used the result and the checkpoint has none (REQ-039, REQ-040).
- PR B: Given a Management session of tenant A, when `app.agent_source_credential('jira')` runs, then it returns tenant A's `jira` ciphertext; another tenant's source gives NULL, an unknown source gives 22023, no `management` role gives 42501; the function is SECURITY DEFINER with a pinned `search_path`, owned by `aiad_owner`, with no EXECUTE for PUBLIC or `aiad_worker` (REQ-039, REQ-070).

## Dependencies

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): backlog -> ready
- 2026-12-03 (planner): Requested by the Tech Lead on 2026-12-03. The chat message body has no dashboardId, so API turns run without propose_widget; follow-up AIAD-302 adds dashboardId (API, OpenAPI, chat panel) and binds propose_widget in this builder.
- 2026-12-03 (planner): Tech Lead 2026-12-03: live-lookup credentials through a SECURITY DEFINER function (migration planned as 0034 at that time; see the split entry for the final number), not the worker DB password; no deploy/ change. Brief updated.
- 2026-12-03 (planner): Tech Lead decision 2026-12-03: AIAD-301 is split upfront into two PRs under the same key, each under about 450 changed lines. PR A feat/AIAD-301-agent-composition-root (chat_model, compose, main.py lifespan, SSE/503/cap/tool-set tests; no live lookups). PR B feat/AIAD-301-agent-source-credential (migration 0033_agent_credential_function, down_revision 0032; make_agent_open_connector; source adapter; live-lookup wiring incl. MOCO/HubSpot; credential and live-lookup tests; Tech Lead check line); opens after PR A merges. Estimate M -> L. The item moves to done only when PR B merges. PR #194 (AIAD-172) renumbers its migration to 0034 (down_revision 0033).
