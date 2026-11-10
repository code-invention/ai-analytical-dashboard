---
key: AIAD-32
type: story
title: REQ-020 Record management approval of metric definitions
status: backlog
parent: AIAD-3
labels:
  - backend
  - frontend
---
As a Management user, I want to read each metric definition and record my approval of it, so that everyone can see which definitions management approved and when.

## Acceptance criteria
- Given the metrics screen, when I open a metric, then I see its definition text, version, status (draft or approved), approver and approval date.
- Given a draft definition, when a Management user approves it, then AIAD saves the approver, the date and the version, and the status becomes "approved".
- Given an approved definition, when an Admin changes it, then AIAD creates a new draft version and keeps the approved version in use until management approves the new one.

## Notes
- Requirement: REQ-020 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.3, 4.11.
- The PRD says management (the COO) approves metrics by the end of Sprint 1 but does not say how the approval is recorded (OQ-06). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-020], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
