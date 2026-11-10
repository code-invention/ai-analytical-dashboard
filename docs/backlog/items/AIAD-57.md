---
key: AIAD-57
type: story
title: REQ-045 Sync GitHub repositories, pull requests and commits
status: backlog
parent: AIAD-8
labels:
  - backend
  - data
---
As a Management user, I want GitHub repositories, pull requests and commits in AIAD, so that I can see development activity per project.

## Acceptance criteria
- Given GitHub access for a tenant, when the connector runs, then it uses the connector contract (REQ-001) and stores repositories, pull requests and commits.
- Given the GitHub connector, when it runs, then its status appears in the sync overview (REQ-058).

## Notes
- Requirement: REQ-045 in docs/requirements.md (user story).
- Priority: Could. PRD reference: 4.8.
- The Tech Lead decides after Sprint 1. Fields per entity are open (OQ-29). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-045], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
