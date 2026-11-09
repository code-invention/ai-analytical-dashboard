---
key: AIAD-84
type: story
title: REQ-072 Answer AI questions typically within 15 seconds
status: backlog
parent: AIAD-12
labels:
  - ai
  - backend
---
As a Management user, I want AI answers within seconds, so that the chat is faster than asking a colleague.

**Requirement:** AI answers take typically 15 seconds or less and 30 seconds at most.

**Target:** Median <= 15 s and maximum <= 30 s over the evaluation set. At 30 s the answer stops and the user sees a clear message.

## Acceptance criteria
- Given the evaluation set, when it runs, then the median answer time is 15 seconds or less and no answer takes more than 30 seconds.
- Given an answer that reaches 30 seconds, when the limit is hit, then AIAD stops it and tells the user.

## Notes
- Requirement: REQ-072 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 10 SC6.

## Definition of done
Tests tagged [REQ-072], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
