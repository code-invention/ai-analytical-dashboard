---
key: AIAD-257
type: task
title: "External: Entra security groups and group map for Dev login access"
status: done
parent: AIAD-62
labels:
  - devops
  - risk:high
  - sprint-1
  - external
estimate: S
rank: 1520
---
## Goal
Work for IT Operations; no agent work. Users can sign in on Dev. Today every account sees /no-access on Dev, because the tenant group map is empty. Tech Lead decision 2026-11-24.

## Steps (IT Operations)
1. Create Entra security groups for AIAD: Management and Admin, for the Code-invention tenant first.
2. Add the Tech Lead's account to the groups.
3. Enable the groups claim for the ID token in the AIAD app registration.
4. On the Dev VM, run `docker compose run --rm migrate aiad tenant-groups set code-invention <management|admin> <group-object-id>` for each group (backend/README.md, "Entra group map").

Do not record group object IDs or account names in the repository.

## Acceptance checks
- The Tech Lead signs in on Dev and sees the app, not /no-access.

## Dependencies
AIAD-124 (done).

## Log
- 2026-11-24 (orchestrator): created
- 2026-11-24 (orchestrator): 2026-11-24 IT Operations (relayed by the Tech Lead): done for Dev. Security groups created with the convention AIAD-<Tenant>-<Role> (Management and Admin for Code Invention); groups claim on (security groups, group ID, only groups assigned to the app) in the Dev + Staging app registration; both tenant-groups set commands run on the Dev VM. The Tech Lead's sign-in on Dev works. Staging is not linked yet: main has only the initial commit, so Staging has no login code. Follow-up: AIAD-259.
- 2026-11-24 (orchestrator): backlog -> done
