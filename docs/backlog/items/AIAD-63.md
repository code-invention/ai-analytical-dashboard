---
key: AIAD-63
type: story
title: REQ-051 Set up the Code Invention and EW-Tec tenants
status: backlog
parent: AIAD-10
labels:
  - backend
  - devops
  - risk:high
---
As an Admin, I want Code Invention (including futurebrains) and EW-Tec as two separate tenants, so that each company has its own connectors, credentials, data and users.

## Acceptance criteria
- Given the tenant setup, when it is done, then AIAD has two tenants, each with its own connectors, credentials, data and users.
- Given a user in an Entra group of one tenant, when the user signs in, then AIAD assigns the user to that tenant only.
- Given a user in the groups of both tenants, when the user signs in, then the user works in one tenant at a time and sees which tenant is active.

## Notes
- Requirement: REQ-051 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 3, A.2.
- Self-service tenant onboarding is out of scope. The tenant switch is a proposed default (OQ-23). EW-Tec Entra setup: OQ-11. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-051], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
