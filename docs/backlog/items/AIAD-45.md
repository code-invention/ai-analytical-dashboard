---
key: AIAD-45
type: story
title: REQ-033 Create personal dashboards and share them within management
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
---
As a Management user, I want to create personal dashboards and share them with other management users of my company, so that I can keep and share the views I need.

## Acceptance criteria
- Given the dashboard list, when I create a dashboard and add widgets, then AIAD saves it as mine.
- Given my dashboard, when I share it, then only management users of my tenant can open it.
- Given a dashboard shared with me, when I open it, then I can view it but not change it.

## Notes
- Requirement: REQ-033 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5.
- View-only sharing is a proposed default (OQ-16). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-033], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
