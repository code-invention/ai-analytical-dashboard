---
key: AIAD-48
type: story
title: REQ-036 Show metric, freshness and query with every answer
status: backlog
parent: AIAD-6
labels:
  - ai
  - frontend
---
As a Management user, I want each answer to show the metric, the data freshness and the query that it used, so that I can trust and check the answer.

## Acceptance criteria
- Given any answer based on data, when it is shown, then it lists the metrics used (with definition version), the last sync time of each source used and the query or tool calls.
- Given a question that the data cannot answer with confidence, when the AI answers, then it says that it is not sure and does not guess a number.

## Notes
- Requirement: REQ-036 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6, 1 G5.

## Definition of done
Tests tagged [REQ-036], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
