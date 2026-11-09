---
key: AIAD-94
type: story
title: REQ-082 Retain the audit log for 12 months
status: backlog
parent: AIAD-12
labels:
  - backend
  - risk:high
---
As an Admin, I want audit entries kept for 12 months and then deleted, so that we can investigate past use and keep no data longer than needed.

**Requirement:** Audit log retention is 12 months.

**Target:** 100% of entries younger than 12 months available; 0 entries older than 12 months plus 1 day (daily deletion job).

## Acceptance criteria
- Given audit entries older than 12 months, when the daily retention job runs, then it deletes them.
- Given audit entries younger than 12 months, when an Admin searches, then they are available.

## Notes
- Requirement: REQ-082 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 4.10, 5.

## Definition of done
Tests tagged [REQ-082], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
