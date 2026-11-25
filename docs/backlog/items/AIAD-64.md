---
key: AIAD-64
type: story
title: REQ-052 Assign roles from Entra ID groups per tenant
status: backlog
parent: AIAD-10
labels:
  - backend
  - risk:high
---
As an Admin, I want AIAD roles to come from the Entra groups "AIAD-<Tenant>-Management" and "AIAD-<Tenant>-Admin" of each tenant, so that IT Operations manages access in one place.

## Acceptance criteria
- Given a member of a tenant's "AIAD-<Tenant>-Management" group, when the user signs in, then the user has the Management role in that tenant.
- Given a member of a tenant's "AIAD-<Tenant>-Admin" group, when the user signs in, then the user has the Admin role in that tenant.
- Given a user in no AIAD group, when the user signs in, then AIAD shows "no access" and no data.
- Given a group change in Entra ID, when the user signs in again, then AIAD applies the new roles.

## Notes
- Requirement: REQ-052 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 2, 4.10.

## Definition of done
Tests tagged [REQ-052], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
