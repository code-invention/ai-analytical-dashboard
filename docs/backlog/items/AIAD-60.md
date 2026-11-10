---
key: AIAD-60
type: story
title: REQ-048 Replace a dataset by uploading it again
status: backlog
parent: AIAD-9
labels:
  - backend
  - data
---
As a Management user, I want a new upload of a dataset to replace the old one, so that the data stays current without duplicates.

## Acceptance criteria
- Given an existing dataset, when I upload a new file for it and confirm the mapping, then AIAD replaces all old rows with the new rows.
- Given the replaced dataset, when a widget or the AI uses it, then it shows only the new data.

## Notes
- Requirement: REQ-048 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.9.

## Definition of done
Tests tagged [REQ-048], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
