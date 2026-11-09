---
key: AIAD-65
type: story
title: REQ-053 Restrict the Admin role to configuration only
status: backlog
parent: AIAD-10
labels:
  - backend
  - risk:high
---
As a Management user, I want Admins without the Management role to see no business data, so that configuration access never becomes data access.

## Acceptance criteria
- Given an Admin without the Management role, when the Admin calls any dashboard, chat or data API, then AIAD returns HTTP 403.
- Given an Admin without the Management role, when a query runs under the Admin's database context, then row-level security returns no business rows.
- Given internal cost rates, when any user without the Management role asks for them, then AIAD returns none.

## Notes
- Requirement: REQ-053 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 2, 4.10, 10 SC9.

## Definition of done
Tests tagged [REQ-053], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
