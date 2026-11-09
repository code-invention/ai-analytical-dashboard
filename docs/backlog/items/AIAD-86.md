---
key: AIAD-86
type: story
title: REQ-074 Meet availability, RPO and RTO targets
status: backlog
parent: AIAD-12
labels:
  - devops
---
As a Management user, I want AIAD to be available in business hours and to recover fast after a failure, so that I can rely on it for daily work.

**Requirement:** Availability 99% during business hours (Monday to Friday, 08:00-18:00 CET). RPO 24 hours. RTO 1 business day. No on-call.

**Target:** >= 99% of business-hour minutes per month with `/health` = 200 (uptime check). Restore test restores a backup no older than 24 hours within 1 business day.

## Acceptance criteria
- Given the monthly uptime report, when it is reviewed, then Production is up at least 99% of business hours.
- Given the monthly restore test, when it runs, then the restored data is at most 24 hours old and the restore ends within 1 business day.

## Notes
- Requirement: REQ-074 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.

## Definition of done
Tests tagged [REQ-074], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
