---
key: AIAD-33
type: story
title: REQ-021 Index TeamOS pages for semantic search
status: backlog
parent: AIAD-4
labels:
  - ai
  - data
  - risk:high
---
As a Management user, I want TeamOS client, process and knowledge pages in a searchable index, so that the AI can answer questions about client context and processes.

## Acceptance criteria
- Given the TeamOS pages in scope, when the index job runs, then AIAD stores chunks with embeddings and with client, project, source and date tags.
- Given a page on the excluded-pages list, when the index job runs, then the index contains no chunk of that page.
- Given a page that changed or was deleted in TeamOS, when the next sync ends, then the index holds only the current content of that page or no content.

## Notes
- Requirement: REQ-021 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.4.
- Which TeamOS pages the index includes is "not decided yet" (PRD section 3, OQ-21). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-021], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
