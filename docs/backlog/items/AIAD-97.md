---
key: AIAD-97
type: story
title: REQ-085 Onboard the EW-Tec and futurebrains tenants after Code Invention
status: backlog
parent: AIAD-10
labels:
  - backend
  - devops
  - data
  - risk:high
---
As an Admin, I want to onboard EW-Tec and futurebrains after Code Invention through a fixed checklist and configuration only, so that each company joins safely without a code change and without risk to the tenants that are already live.

## Acceptance criteria
- Given a tenant to onboard (EW-Tec or futurebrains), when the Admin starts the onboarding, then the checklist requires: a named contact for UAT and metric approval (OQ-03), the list of connected sources (OQ-04), the Entra groups (OQ-11) and the excluded-pages list (REQ-057).
- Given a checklist item that is missing, when someone tries to connect a source of that tenant with real data, then the onboarding checklist blocks the connection.
- Given a complete checklist, when the Admin onboards the tenant, then only configuration changes are needed (connectors, credentials, Entra group mapping, excluded pages, AI caps) and no code change or new release.
- Given a tenant that is already live, when another tenant is onboarded and its backfill runs, then the live tenant still meets the freshness target (REQ-075) and has no downtime.
- Given the onboarded tenant, when the isolation test suite (REQ-066) runs, then it includes the new tenant and finds no row of another tenant.

## Notes
- Requirement: REQ-085 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 3, 10, A.2.
- Added on 2026-11-10 from the Tech Lead's decisions (three tenants, rollout order). No written agreement, no signed sign-off document, no change request and no fixed date are needed (Tech Lead decision, 2026-11-10; OQ-01, OQ-03, OQ-44). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-085], docs, reviewed, deployed to Dev.

## Log
- 2026-11-10 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's answers of 2026-11-10 (OQ-01, OQ-03, OQ-43, OQ-44)
