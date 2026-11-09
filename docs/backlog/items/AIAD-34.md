---
key: AIAD-34
type: story
title: REQ-022 Search knowledge with hybrid retrieval and filters
status: backlog
parent: AIAD-4
labels:
  - ai
  - backend
---
As a Management user, I want the AI to find relevant text by meaning and by keywords, so that answers about text sources find the right pages.

## Acceptance criteria
- Given a search query, when the `search_knowledge` tool runs, then it combines vector similarity and Postgres full-text search and returns chunk text, source link and date.
- Given filters for client, source and date, when the tool runs, then it returns only matching chunks.
- Given a user of tenant A, when the tool runs, then it returns no chunk of tenant B.

## Notes
- Requirement: REQ-022 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.4.
- Add reranking only if the evaluation set shows noisy results. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-022], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
