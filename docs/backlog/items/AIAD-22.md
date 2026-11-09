---
key: AIAD-22
type: story
title: REQ-010 Select Jira projects and sync filters per connector
status: backlog
parent: AIAD-1
labels:
  - backend
  - frontend
---
As an Admin, I want to select which Jira projects, spaces and fields each connector syncs, so that AIAD syncs only the data that the tenant needs.

## Acceptance criteria
- Given the Jira connector settings, when the Admin selects projects and saves, then the next sync includes only those projects.
- Given the project list, when the Admin opens it, then the TAL project cannot be selected.
- Given changed filters, when the Admin saves them, then the next sync applies them and the reconciliation (REQ-009) removes data that is now out of scope.

## Notes
- Requirement: REQ-010 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1.
- The PRD says "users choose" Jira projects (4.1) and lists Jira project selection under Admin (section 2). Default: Admin. See OQ-13. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-010], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
