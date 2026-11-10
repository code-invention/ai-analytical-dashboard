---
key: AIAD-18
type: story
title: REQ-006 Sync HubSpot companies, deals and owners
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want HubSpot companies, deals, deal-to-company links and owners in AIAD, so that AIAD can show the pipeline per client and next to capacity.

## Acceptance criteria
- Given the HubSpot private app token, when the HubSpot sync runs, then AIAD stores companies, deals (pipeline, stage, amount, close date, owner), deal-to-company links and owners.
- Given HubSpot contacts, notes, emails and activity history, when the HubSpot sync runs, then AIAD stores none of them, and no contact personal detail beyond name and company.

## Notes
- Requirement: REQ-006 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.

## Definition of done
Tests tagged [REQ-006], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
