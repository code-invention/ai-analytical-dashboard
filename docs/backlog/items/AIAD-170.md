---
key: AIAD-170
type: task
title: Build the chat panel with streamed answers, sessions and inline widgets
status: done
parent: AIAD-47
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2200
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/178
---
## Goal
A chat panel streams `token` events into the answer, renders `widget` events with the `WidgetRenderer`, shows `status` steps, shows the stop message on `error`, lists the user's sessions and continues an old session.

Brief: [docs/tasks/AIAD-170.md](../../tasks/AIAD-170.md) · Requirements: REQ-035, REQ-072, REQ-040, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-170-chat-panel-streaming`

## Areas likely touched
- `frontend/src/features/chat/ChatPanel.tsx`, `chat/useChatStream.ts`, `chat/SessionList.tsx`
- tests next to the components; `frontend/e2e/chat.spec.ts` (mocked SSE)

## Acceptance checks
- Given a streamed answer, when tokens arrive, then text appears before `done` (REQ-035).
- Given an `error` event after 30 s, when shown, then the user sees a clear message (REQ-072).

## Dependencies
- AIAD-279
- AIAD-162
- AIAD-148

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (planner): Depends on AIAD-279 (design tokens theme), so this task builds on the token theme (Tech Lead 2026-12-01).
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (orchestrator): ready -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-02 (orchestrator): Size exception accepted by the Orchestrator: about 650 lines, about 280 are tests (review #178 finding 3)
- 2026-12-02 (orchestrator): in_review -> done
