---
key: AIAD-85
type: story
title: REQ-073 Support 50 concurrent users
status: backlog
parent: AIAD-12
labels:
  - backend
  - devops
---
As a Management user, I want AIAD to stay responsive when many colleagues use it, so that busy times do not slow me down.

**Requirement:** The system supports up to 50 concurrent users within the Production resource limits (2 vCPU, 6 GB RAM).

**Target:** 50 concurrent simulated users for 15 minutes: error rate < 1% and the targets of REQ-071 and REQ-072 still met (test profile proposed).

## Acceptance criteria
- Given 50 simulated concurrent users on a Production-sized environment, when the load test runs, then the error rate stays under 1% and the dashboard and AI targets hold.

## Notes
- Requirement: REQ-073 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.

## Definition of done
Tests tagged [REQ-073], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
