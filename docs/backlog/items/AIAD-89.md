---
key: AIAD-89
type: story
title: REQ-077 Minimize stored data and enforce the never-store list
status: backlog
parent: AIAD-12
labels:
  - data
  - backend
  - risk:high
---
As a Management user, I want AIAD to store only the data that it needs, so that we protect personal data and follow GDPR.

**Requirement:** AIAD stores only what dashboards, trends, cross-tool links or access rules need, indexes text that people search, and fetches the rest live. It never stores IBAN, credit number, home address, birthday, absence type, salaries, Jira worklogs, the TAL Jira project, excluded TeamOS pages (including HR pages), or HubSpot contact details beyond name and company. Absences are stored only as "absent". Raw payloads are kept only for stored entities. The rules apply in every environment.

**Target:** 0 never-store fields found by an automated scan of `raw`, `core`, the index and the logs after a full sync of synthetic data that contains them. The PII inventory in `docs/architecture.md` covers 100% of stored personal fields.

## Acceptance criteria
- Given synthetic source data that contains every never-store field, when a full sync runs, then a scan of `raw`, `core`, the index and the logs finds none of them.
- Given the PII inventory, when the reviewer compares it with the schema, then every stored personal field is listed.

## Notes
- Requirement: REQ-077 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 6, 4.10.

## Definition of done
Tests tagged [REQ-077], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
