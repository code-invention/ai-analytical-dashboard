---
key: AIAD-54
type: story
title: REQ-042 Preview AI-proposed widgets in the chat
status: backlog
parent: AIAD-7
labels:
  - ai
  - frontend
---
As a Management user, I want the AI to propose a new or changed widget as a preview in the chat, so that I can see the result before it changes my dashboard.

## Acceptance criteria
- Given a request for a new widget, when the agent calls `propose_widget`, then the chat shows a preview rendered from a valid widget spec.
- Given a request to change an existing widget, when the agent proposes the change, then the chat shows the current and the proposed widget.
- Given a proposal, when it is shown, then AIAD has written nothing to the `app` schema.

## Notes
- Requirement: REQ-042 in docs/requirements.md (user story).
- Priority: Should. PRD reference: 4.7.

## Definition of done
Tests tagged [REQ-042], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-12-18 (orchestrator): The acceptance criteria of this requirement changed in docs/requirements.md (Tech Lead, 2026-12-18, AIAD-521, PR #445). That file is the source; the criteria above are the text of 2026-11-09.
