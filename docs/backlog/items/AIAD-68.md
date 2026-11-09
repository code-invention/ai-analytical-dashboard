---
key: AIAD-68
type: story
title: REQ-056 Review the audit log as an Admin
status: backlog
parent: AIAD-10
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to search the audit log of my tenant by user, date and tool, so that I can check AI use and investigate problems.

## Acceptance criteria
- Given the audit log screen, when I filter by user, date range or tool, then AIAD shows the matching entries of my tenant only.
- Given an Admin without the Management role, when the Admin opens an entry, then AIAD shows only the content that OQ-05 allows.

## Notes
- Requirement: REQ-056 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 2, 4.10.
- The audit log holds questions and queries about business data. How much an Admin without Management may see is open (OQ-05). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-056], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
