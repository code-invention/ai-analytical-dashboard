---
key: AIAD-17
type: story
title: REQ-005 Sync TeamOS project and client page properties
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want the TeamOS projects database and client page properties in AIAD, so that AIAD can link client context to projects and clients.

## Acceptance criteria
- Given the pages shared with the Notion integration, when the TeamOS sync runs, then AIAD stores the projects database (name, client, status, team and roles) and the client page properties.
- Given a page on the excluded-pages list (REQ-057), when the TeamOS sync runs, then AIAD stores and indexes nothing from that page.
- Given a page that is not shared with the integration, when the TeamOS sync runs, then AIAD has no data from that page.

## Notes
- Requirement: REQ-005 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.
- TeamOS gives context and knowledge, not metrics. Text indexing is REQ-021. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-005], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
