---
key: AIAD-51
type: story
title: REQ-039 Look up live detail that AIAD does not store
status: backlog
parent: AIAD-6
labels:
  - ai
  - backend
  - risk:high
---
As a Management user, I want the AI to fetch detail that AIAD does not store, such as Jira comments or HubSpot notes, at question time, so that I get detailed answers without AIAD copying more data.

## Acceptance criteria
- Given a question that needs non-stored detail (MOCO time entry descriptions and contact details; Jira comments, attachments, history and linked issues; the latest TeamOS page; HubSpot contacts, notes, emails and activity), when the agent answers, then it calls the live lookup tool of that source with the tenant's read-only credentials.
- Given the TAL Jira project or an excluded TeamOS page, when the agent asks for live detail, then the tool returns nothing.
- Given a live lookup result, when the answer is complete, then AIAD does not write the result to the `raw`, `core` or `curated` schemas.

## Notes
- Requirement: REQ-039 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6, 6.
- Whether live results may stay in the saved chat history is open (OQ-15). MOCO MCP versus API is checked in Sprint 1 (OQ-26). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-039], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
