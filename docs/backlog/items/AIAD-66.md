---
key: AIAD-66
type: story
title: REQ-054 Prepare inactive roles and prove their scope with test users
status: backlog
parent: AIAD-10
labels:
  - backend
  - data
  - risk:high
---
As a Tech Lead, I want the employee, team lead and client roles designed in the access rules but not active, so that AIAD can activate them later without a redesign.

## Acceptance criteria
- Given the access design, when the roles are reviewed, then employee (own records), team lead (own team) and client (own projects) have row-level security policies.
- Given test users for these roles in automated tests with synthetic data, when they query every curated view, then they see only data inside their scope.
- Given Production, when a user signs in, then no Entra group assigns these roles and the UI shows no page for them.

## Notes
- Requirement: REQ-054 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 2, 4.10, 10 SC9.
- The team lead scope is "TBD when activated" in the PRD. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-054], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
