---
key: AIAD-31
type: story
title: REQ-019 Expose approved metrics as read-only curated views
status: backlog
parent: AIAD-3
labels:
  - data
  - backend
  - risk:high
---
As a Management user, I want utilization, billable ratio, budget burn, revenue, revenue forecast, project margin, unbilled hours, pipeline and delivery health as curated views, so that every dashboard and AI answer uses the same definitions.

## Acceptance criteria
- Given each of the nine metrics in PRD 4.3, when a client queries its curated view, then the view returns the metric per period and per the dimensions it supports (person, team, client, project).
- Given the AI database role or the app database role, when it tries to insert, update or delete in the `curated` schema, then the database rejects the statement.
- Given the project margin metric, when a user without the Management role queries it, then AIAD returns no internal cost rates and no margin values.
- Given a metric whose definition management has not approved yet, when a widget or answer shows it, then it labels the metric as "draft definition".

## Notes
- Requirement: REQ-019 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.3, App. B.
- Open definition details: OQ-07. The "draft definition" label is a proposed default (OQ-06). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-019], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
