---
key: AIAD-70
type: story
title: REQ-058 View the sync overview with errors per connector
status: backlog
parent: AIAD-11
labels:
  - backend
  - frontend
---
As an Admin, I want an overview of every connector with status, last run and errors, so that I find and fix sync problems fast.

## Acceptance criteria
- Given the sync overview, when I open it, then I see per connector its status, last run time, duration, record counts and the last error message.
- Given a connector, when I open its history, then I see its recent runs with their results.

## Notes
- Requirement: REQ-058 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 4.11.

## Definition of done
Tests tagged [REQ-058], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
