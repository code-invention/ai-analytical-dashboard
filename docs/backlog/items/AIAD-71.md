---
key: AIAD-71
type: story
title: REQ-059 Track AI usage per tenant
status: backlog
parent: AIAD-11
labels:
  - backend
  - frontend
  - ai
---
As an Admin, I want to see AI tokens and cost per day and month for my tenant, so that I can control AI spend.

## Acceptance criteria
- Given the AI usage screen, when I open it, then AIAD shows tokens and cost per day and per month from the audit log.
- Given a monthly cap (REQ-060), when I open the screen, then it shows usage as a share of the cap.

## Notes
- Requirement: REQ-059 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.11, 5.

## Definition of done
Tests tagged [REQ-059], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
