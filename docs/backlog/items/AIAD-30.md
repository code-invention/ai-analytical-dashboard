---
key: AIAD-30
type: story
title: REQ-018 Link people across Entra ID, MOCO and Jira
status: backlog
parent: AIAD-3
labels:
  - data
  - backend
  - risk:high
---
As an Admin, I want AIAD to match people across Entra ID, MOCO and Jira by company email, with manual overrides, so that per-person metrics combine hours and delivery data correctly.

## Acceptance criteria
- Given the same company email in Entra ID, MOCO and Jira (case ignored), when the sync runs, then AIAD links the three records to one person.
- Given a person without a match, when the Admin opens the people mapping, then the person appears in the "unmatched" list.
- Given a manual override, when later syncs run, then the override stays in place.

## Notes
- Requirement: REQ-018 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.3.

## Definition of done
Tests tagged [REQ-018], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
