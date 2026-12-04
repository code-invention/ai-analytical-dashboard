---
key: AIAD-50
type: story
title: REQ-038 Answer text questions with knowledge search and entity resolution
status: backlog
parent: AIAD-6
labels:
  - ai
  - backend
---
As a Management user, I want the AI to search text sources and to understand client and project names, so that I can ask about "Acme" without knowing the system IDs.

## Acceptance criteria
- Given a question about client context or processes, when the agent answers, then it uses `search_knowledge` and cites the source pages.
- Given a name such as "Acme", when the agent calls `resolve_entity`, then it maps the name to the matching AIAD client or project.
- Given a name that matches more than one record, when the agent resolves it, then it asks me which record I mean.
- Given a person name such as "Synthetic Person 003", when the agent calls `resolve_entity`, then it maps the name to the matching person of my tenant, and the agent uses that person ID as the person filter of a metric (Tech Lead, 2026-12-04, AIAD-332).

## Notes
- Requirement: REQ-038 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.4, 4.6.

## Definition of done
Tests tagged [REQ-038], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
