---
key: AIAD-59
type: story
title: REQ-047 Confirm the AI-proposed column mapping of an upload
status: backlog
parent: AIAD-9
labels:
  - ai
  - frontend
  - backend
---
As a Management user, I want the AI to propose a column mapping that I can change and confirm, so that uploaded data gets the right meaning without manual setup.

## Acceptance criteria
- Given an uploaded file, when AIAD reads it, then the AI proposes a name and a type for each column.
- Given the proposal, when I change and confirm it, then AIAD saves the mapping.
- Given an upload without a confirmed mapping, when a widget or the AI looks for data, then the upload is not available.

## Notes
- Requirement: REQ-047 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.9.

## Definition of done
Tests tagged [REQ-047], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
