---
key: AIAD-27
type: story
title: REQ-015 Keep polling as backup for webhook sources
status: backlog
parent: AIAD-2
labels:
  - backend
---
As a Management user, I want hourly polling to continue when a source has webhooks, so that a missed webhook never leaves data stale for more than one hour.

## Acceptance criteria
- Given a source with webhooks, when a webhook is lost, then the next hourly poll picks up the change.
- Given a source with working webhooks, when a record changes, then AIAD shows the change within 5 minutes (REQ-075).

## Notes
- Requirement: REQ-015 in docs/requirements.md (user story).
- Priority: Could. PRD reference: 4.2.

## Definition of done
Tests tagged [REQ-015], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
