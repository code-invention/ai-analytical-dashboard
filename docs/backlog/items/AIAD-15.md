---
key: AIAD-15
type: story
title: REQ-003 Sync MOCO hours, budgets, invoices and planned billing
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want MOCO people, contracts, time entries, projects, tasks, clients, invoices, planned billing and internal cost rates in AIAD, so that AIAD can calculate utilization, revenue, budget burn and margin.

## Acceptance criteria
- Given in-scope MOCO data, when the MOCO sync runs, then AIAD stores only these fields: people (name, email, team, active), employment contracts (target hours), time entries (date, hours, billable, project, task, person), projects, tasks, clients, invoices, planned billing, internal cost rates and absences.
- Given an absence in MOCO, when AIAD syncs it, then AIAD stores only that the person is "absent" for that time and never the absence type.
- Given a MOCO payload that contains IBAN, credit number, home address, birthday or salary data, when AIAD syncs it, then none of these values appear in the `raw` or `core` schemas or in the logs.
- Given a time entry description or contact detail, when AIAD syncs MOCO, then AIAD does not store it (it is fetched live, REQ-039).

## Notes
- Requirement: REQ-003 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.

## Definition of done
Tests tagged [REQ-003], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
