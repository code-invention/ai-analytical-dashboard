---
key: AIAD-162
type: task
title: Add chat session endpoints and the SSE message stream
status: done
parent: AIAD-47
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2120
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/169
---
## Goal
`GET/POST /api/chat/sessions`, `GET/DELETE /api/chat/sessions/{id}` (owner only) and `POST /api/chat/sessions/{id}/messages` returning `text/event-stream` with events `status`, `token`, `widget`, `proposal`, `sources`, `error`, `done` and a comment heartbeat every 10 s.

Brief: [docs/tasks/AIAD-162.md](../../tasks/AIAD-162.md) · Requirements: REQ-035, REQ-036, REQ-040, REQ-072 · Sprint: 2 · Branch: `feat/AIAD-162-chat-sessions-sse`

## Areas likely touched
- `backend/src/aiad/api/chat.py`, `backend/src/aiad/agent/stream.py`
- `backend/migrations/versions/0019_chat_session.py`
- `backend/tests/api/test_chat.py`

## Acceptance checks
- Given a question, when the stream starts, then the first `token` event arrives before `done` (REQ-035).
- Given another user, when it opens my session, then AIAD returns 404 (REQ-040).
- Given any answer from data, when `done` arrives, then a `sources` event with metrics, versions, freshness and queries came before it (REQ-036).

## Dependencies
- AIAD-161
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
