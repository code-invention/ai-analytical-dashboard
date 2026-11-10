---
key: AIAD-28
type: story
title: REQ-016 Store all sources in one canonical tenant-scoped model
status: backlog
parent: AIAD-3
labels:
  - data
  - backend
  - risk:high
---
As a Management user, I want all sources in one canonical model, so that dashboards and the AI always use the same numbers.

## Acceptance criteria
- Given the canonical entities (client, project, person, team, time entry, budget, invoice, planned billing, deal, issue, sprint, document chunk, uploaded dataset), when the schema is migrated, then each entity exists in the `core` schema.
- Given any table in the `raw`, `core`, `curated` and `app` schemas, when a test inspects the schema, then the table has a non-null `tenant_id` column.
- Given a field that no KPI, trend, cross-tool link or access rule needs, when the data model is reviewed, then the model does not store it.

## Notes
- Requirement: REQ-016 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.3.

## Definition of done
Tests tagged [REQ-016], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
