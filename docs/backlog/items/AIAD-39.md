---
key: AIAD-39
type: story
title: REQ-027 Filter dashboards by date range and client
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
---
As a Management user, I want global date and client filters on each dashboard, so that all widgets show the same period and client.

## Acceptance criteria
- Given a dashboard, when I set the date range or the client filter, then every widget that supports the dimension applies it.
- Given a widget that cannot apply a filter, when the filter is set, then the widget shows a note that the filter does not apply.

## Notes
- Requirement: REQ-027 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5.

## Definition of done
Tests tagged [REQ-027], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
