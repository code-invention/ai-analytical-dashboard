---
key: AIAD-74
type: story
title: REQ-062 Report application health at /health
status: backlog
parent: AIAD-11
labels:
  - backend
  - devops
---
As an IT Operations admin, I want a health endpoint on each environment, so that the uptime check and the deploy job know when AIAD is up.

## Acceptance criteria
- Given a running environment, when a client calls `GET /health` through `web`, then AIAD returns HTTP 200.
- Given the API or the database is down, when a client calls `/health`, then AIAD returns a non-200 status.
- Given any `/health` response, when it is returned, then it contains no data, versions of dependencies or secrets.

## Notes
- Requirement: REQ-062 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 7.

## Definition of done
Tests tagged [REQ-062], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
