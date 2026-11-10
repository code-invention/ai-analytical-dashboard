---
key: AIAD-87
type: story
title: REQ-075 Keep data fresh within the targets
status: backlog
parent: AIAD-12
labels:
  - backend
  - data
---
As a Management user, I want current data, so that I decide on today's numbers.

**Requirement:** Freshness is 1 hour or less for sources on polling and 5 minutes or less for sources with webhooks (if REQ-014 ships). Deleted records disappear after the nightly reconciliation.

**Target:** For 95% of hours in a week, each polled source has a successful sync less than 60 minutes old (proposed measure). Webhook changes visible within 5 minutes. Deleted records gone within 24 hours.

## Acceptance criteria
- Given a week of sync run logs, when the freshness report runs, then each polled source meets the 60-minute target for at least 95% of hours.
- Given a record deleted in a source, when 24 hours have passed, then AIAD no longer shows it.

## Notes
- Requirement: REQ-075 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 10 SC2.

## Definition of done
Tests tagged [REQ-075], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
