---
key: AIAD-302
type: task
title: Send the dashboard ID with chat messages and turn on propose_widget for
  dashboard chats
status: done
parent: AIAD-54
labels:
  - backend
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 2255
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/204
---
## Goal
A chat opened from a dashboard sends `dashboardId` with each message (API, OpenAPI, chat panel). When the user owns that dashboard, the AIAD-301 builder binds `propose_widget`, so the agent can propose a widget and the stream emits a `proposal` event. Without the ID, chat works as before.

Brief: [docs/tasks/AIAD-302.md](../../tasks/AIAD-302.md) · Requirements: REQ-042, REQ-043, REQ-035 · Sprint: 2 · Branch: `feat/AIAD-302-chat-dashboard-id`

## Areas likely touched
- `backend/src/aiad/api/chat.py`, `backend/src/aiad/agent/compose.py`, `docs/api/openapi.yaml`
- `frontend/src/routes/dashboards/$id.tsx`, `frontend/src/routes/chat.tsx`, `frontend/src/features/chat/ChatPanel.tsx`, `useChatStream.ts`
- `backend/tests/api/test_chat_wiring.py`, `frontend/src/features/chat/chat.test.tsx`, `frontend/e2e/chat.spec.ts`

## Acceptance checks
- Given a chat opened from an owned dashboard and a fake model that calls `propose_widget`, when a message is sent, then a `proposal` event arrives before `done` and nothing is written to `app` (REQ-042, REQ-043).
- Given a `dashboardId` the user cannot see, when posted, then the API answers 404 and calls no model (REQ-043).
- Given no `dashboardId`, when a message is sent, then the turn has no `propose_widget` (REQ-035).

## Dependencies
- AIAD-301

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Requested by the Tech Lead on 2026-12-03 as the follow-up of AIAD-301. Related: AIAD-176 (approvals API) and AIAD-177 (proposal card) are independent of this task; the full propose-approve-apply flow works when AIAD-301, AIAD-302, AIAD-176 and AIAD-177 are done. Rank 2255 puts it right before AIAD-176 and AIAD-177.
- 2026-12-03 (planner): risk:medium -> risk:high (PR #196 review finding 5: authorization check on a client-sent dashboard ID; widget specs go to the model provider). Access check uses dashboards.service._find and row.own, not _owned (finding 4).
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
