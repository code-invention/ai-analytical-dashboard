---
key: AIAD-83
type: story
title: REQ-071 Load prebuilt dashboards in under 2 seconds
status: backlog
parent: AIAD-12
labels:
  - frontend
  - backend
---
As a Management user, I want prebuilt dashboards to open fast, so that I use them in meetings without waiting.

**Requirement:** The Management Overview, Client 360 and Capacity and Delivery dashboards load fully in under 2 seconds.

**Target:** p95 full load time < 2 s per prebuilt dashboard on Production-like data (24 months, all tenants with data at the time of the test) with up to 50 concurrent users (p95 and the measurement method are proposed, OQ-20).

## Acceptance criteria
- Given 24 months of data and 50 simulated concurrent users, when the performance test opens each prebuilt dashboard, then p95 load time is under 2 seconds.

## Notes
- Requirement: REQ-071 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 10 SC5.

## Definition of done
Tests tagged [REQ-071], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
