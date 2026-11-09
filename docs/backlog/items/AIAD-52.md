---
key: AIAD-52
type: story
title: REQ-040 Keep chat sessions and pending approvals across restarts
status: backlog
parent: AIAD-6
labels:
  - ai
  - backend
---
As a Management user, I want my chat history and pending widget approvals to survive a restart, so that I do not lose my work when AIAD restarts.

## Acceptance criteria
- Given an open chat session, when the API restarts, then I can continue the session with its history.
- Given a pending widget approval, when the API restarts, then the approval is still pending and I can approve or reject it.
- Given my chat sessions, when another user opens the chat, then that user cannot see my sessions.

## Notes
- Requirement: REQ-040 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6.
- AI memory across sessions is out of scope. "Sessions are private to their owner" is a proposed default (OQ-15). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-040], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
