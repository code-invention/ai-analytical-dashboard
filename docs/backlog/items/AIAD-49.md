---
key: AIAD-49
type: story
title: REQ-037 Answer number questions with metric tools and read-only SQL
status: backlog
parent: AIAD-6
labels:
  - ai
  - backend
  - risk:high
---
As a Management user, I want the AI to use approved metric tools first and read-only SQL on curated views second, so that answers use the same numbers as the dashboards.

## Acceptance criteria
- Given a question that a metric answers, when the agent plans, then it calls `get_metric` before `run_curated_sql`.
- Given `run_curated_sql`, when the agent runs a query, then the query runs read-only on curated views only, stops after 10 seconds and returns at most 5,000 rows.
- Given a statement that writes or reads outside the curated views, when the agent sends it, then the database rejects it.
- Given any AI query, when it runs, then it runs under the asking user's role and tenant, so row-level security applies.

## Notes
- Requirement: REQ-037 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6, 5.

## Definition of done
Tests tagged [REQ-037], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
