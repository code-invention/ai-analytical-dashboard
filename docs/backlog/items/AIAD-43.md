---
key: AIAD-43
type: story
title: REQ-031 View the Capacity and Delivery dashboard
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
  - risk:high
---
As a Management user, I want a prebuilt Capacity and Delivery dashboard, so that I can see capacity and delivery health per person, team and project.

## Acceptance criteria
- Given my tenant's data, when I open the Capacity and Delivery dashboard, then it shows utilization and billable ratio per person and per team and delivery health per project.
- Given 24 months of data, when I open the dashboard, then it loads within the target of REQ-071.

## Notes
- Requirement: REQ-031 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5.
- The PRD does not define this dashboard's content. The criteria above are a proposed default (OQ-18). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-031], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
