---
key: AIAD-41
type: story
title: REQ-029 View the Management Overview dashboard
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
  - risk:high
---
As a Management user, I want a prebuilt Management Overview with all approved KPIs, so that I can decide on staffing, losing projects, unbilled work and pipeline against capacity.

## Acceptance criteria
- Given my tenant's data, when I open the Management Overview, then it shows revenue, revenue forecast, project margin, utilization, billable ratio, budget burn, unbilled hours, pipeline and delivery health.
- Given the Management Overview, when I look at utilization and billable ratio, then I can see them per person and per team.
- Given 24 months of data, when I open the dashboard, then it loads within the target of REQ-071.

## Notes
- Requirement: REQ-029 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5, App. B Q1.

## Definition of done
Tests tagged [REQ-029], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
