---
key: AIAD-36
type: story
title: REQ-024 Render widgets from one validated JSON spec
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
---
As a Management user, I want every widget to use one validated JSON spec and one renderer, so that widgets look and behave the same on dashboards and in the chat.

## Acceptance criteria
- Given a valid widget spec of type KPI tile, line chart, bar chart or table, when the dashboard or the chat renders it, then both show the same result.
- Given an invalid widget spec, when someone saves it, then AIAD rejects it with a validation error and saves nothing.
- Given a widget on a dashboard, when new data arrives from a sync, then the widget shows the new values on the next load or refresh without a change to the widget.

## Notes
- Requirement: REQ-024 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5, 8.

## Definition of done
Tests tagged [REQ-024], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-12-18 (orchestrator): The acceptance criteria of this requirement changed in docs/requirements.md (Tech Lead, 2026-12-18, AIAD-521, PR #445). That file is the source; the criteria above are the text of 2026-11-09.
