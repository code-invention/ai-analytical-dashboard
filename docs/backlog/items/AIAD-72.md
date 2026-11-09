---
key: AIAD-72
type: story
title: REQ-060 Set monthly AI token and cost caps per tenant
status: backlog
parent: AIAD-11
labels:
  - backend
  - frontend
  - ai
---
As an Admin, I want to set a monthly token cap and cost cap for my tenant, so that AI spend cannot exceed the agreed limit.

## Acceptance criteria
- Given the caps screen, when I save a token cap and a cost cap, then AIAD applies them from the next question.
- Given a tenant that reaches a cap, when a user asks a question, then AIAD does not call the AI provider and tells the user that the monthly limit is reached.

## Notes
- Requirement: REQ-060 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 5, A.2.
- Behaviour at the cap and any early warning are proposed defaults (OQ-17). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-060], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
