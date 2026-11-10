---
key: AIAD-35
type: story
title: REQ-023 Index Jira issue summaries and descriptions
status: backlog
parent: AIAD-4
labels:
  - ai
  - data
  - risk:high
---
As a Management user, I want Jira issue summaries and descriptions in the search index, so that the AI can answer questions about what a project works on.

## Acceptance criteria
- Given the selected Jira projects, when the index job runs, then AIAD indexes issue summaries and descriptions with client, project, source and date tags.
- Given the TAL project, when the index job runs, then AIAD indexes nothing from it.

## Notes
- Requirement: REQ-023 in docs/requirements.md (user story).
- Priority: Could. PRD reference: 4.4, 6.
- Stretch goal in Sprint 1. PRD 4.4 also names Jira comments, but the data inventory says comments are fetched live (OQ-08). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-023], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
