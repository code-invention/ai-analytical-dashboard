---
key: AIAD-47
type: story
title: REQ-035 Ask questions in a chat panel with streamed answers
status: backlog
parent: AIAD-6
labels:
  - ai
  - frontend
  - backend
---
As a Management user, I want to ask questions in plain language in a chat panel, so that I get answers without building a report.

## Acceptance criteria
- Given the chat panel, when I send a question, then the answer streams through server-sent events and the first text appears before the full answer is ready.
- Given a question that needs numbers, when the answer is ready, then it shows text, a chart or a table, and charts and tables use the widget renderer (REQ-024).
- Given a question in a language other than English, when the AI answers, then it answers in the language of the question.

## Notes
- Requirement: REQ-035 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6, 5.

## Definition of done
Tests tagged [REQ-035], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
