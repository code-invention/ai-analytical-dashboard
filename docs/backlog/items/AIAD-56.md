---
key: AIAD-56
type: story
title: REQ-044 Sync Claude usage and cost data
status: backlog
parent: AIAD-8
labels:
  - backend
  - data
---
As a Management user, I want Claude usage and cost data in AIAD, so that I can see AI tool cost next to project data.

## Acceptance criteria
- Given Claude access for a tenant, when the connector runs, then it uses the connector contract (REQ-001) and stores usage and cost data.
- Given the Claude connector, when it runs, then its status appears in the sync overview (REQ-058).

## Notes
- Requirement: REQ-044 in docs/requirements.md (user story).
- Priority: Could. PRD reference: 4.8.
- The Tech Lead decides after Sprint 1. The data grain (per user, per project, per day) is open (OQ-29). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-044], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
