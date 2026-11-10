---
key: AIAD-25
type: story
title: REQ-013 Show sync status and data freshness in the app
status: backlog
parent: AIAD-1
labels:
  - backend
  - frontend
---
As a Management user, I want to see when each source last synced successfully, so that I know how current the numbers are.

## Acceptance criteria
- Given any page with data, when I look at the status indicator, then it shows the last successful sync time per source of my tenant.
- Given a source whose last sync failed or is older than the freshness target, when I look at the indicator, then it shows a warning with text, not only with color.

## Notes
- Requirement: REQ-013 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1.

## Definition of done
Tests tagged [REQ-013], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
