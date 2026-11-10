---
key: AIAD-63
type: story
title: REQ-051 Set up the Code Invention, EW-Tec and futurebrains tenants
status: backlog
parent: AIAD-10
labels:
  - backend
  - devops
  - risk:high
---
As an Admin, I want Code Invention, EW-Tec and futurebrains as three separate tenants, so that each company has its own connectors, credentials, data, users and Entra groups.

## Acceptance criteria
- Given the tenant setup, when it is done, then AIAD has three tenants (Code Invention, EW-Tec, futurebrains), each with its own connectors, credentials, data, users and Entra groups.
- Given a user in an Entra group of one tenant, when the user signs in, then AIAD assigns the user to that tenant only.
- Given a user in the groups of two or more tenants, when the user signs in, then the user works in one tenant at a time and sees which tenant is active.
- Given the rollout order, when Code Invention goes live, then the EW-Tec and futurebrains tenants hold no real data until their onboarding (REQ-085).

## Notes
- Requirement: REQ-051 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 3, A.2.
- Rollout order: Code Invention first; EW-Tec and futurebrains follow (REQ-085, AIAD-97). Self-service tenant onboarding is out of scope. The tenant switch is a proposed default (OQ-23). EW-Tec and futurebrains Entra setup: OQ-11. futurebrains has its own source accounts, so no connector splits records between tenants (OQ-43, answered). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-051], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
- 2026-11-10 (product-analyst): updated for the Tech Lead's answers of 2026-11-10 (OQ-01, OQ-03, OQ-43, OQ-44)
