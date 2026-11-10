---
key: AIAD-76
type: story
title: REQ-064 Deploy to production after an endpoint security review
status: backlog
parent: AIAD-11
labels:
  - devops
  - risk:high
---
As a Tech Lead, I want AIAD in production behind HTTPS after a security review of the endpoint, so that management can use it safely.

## Acceptance criteria
- Given the production deploy, when it is done, then AIAD runs at https://aiad.code-invention.com behind HTTPS and the Entra login.
- Given the security review, when Gate 4 is decided, then the review has no open high or critical finding.
- Given the production deploy, when it runs, then it runs only through the gated `deploy-prod` workflow after Gate 4, including the Team Lead's go-live approval.

## Notes
- Requirement: REQ-064 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.11, 5, 10 SC1.

## Definition of done
Tests tagged [REQ-064], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
