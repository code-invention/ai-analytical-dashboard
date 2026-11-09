---
key: AIAD-69
type: story
title: REQ-057 Maintain the TeamOS excluded-pages list
status: backlog
parent: AIAD-11
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin, I want to add and remove TeamOS pages on the excluded list, so that HR and other sensitive pages never enter AIAD.

## Acceptance criteria
- Given the excluded-pages screen, when I add a page, then AIAD stores and indexes nothing more from it and removes its existing data by the next reconciliation.
- Given a new tenant, when it is set up, then the list already holds the HR pages that management named.

## Notes
- Requirement: REQ-057 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.11, App. B Q7.
- The initial list per tenant is open (OQ-21). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-057], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
