---
key: AIAD-101
type: task
title: "External: Entra app registration and Code Invention AIAD groups"
status: done
parent: AIAD-62
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 30
---
## Goal
IT Operations creates the single-tenant app registration (one redirect URI per environment) and the groups "AIAD Management – Code Invention" and "AIAD Admin – Code Invention" before the Sprint 1 login task needs them.

Brief: [docs/tasks/AIAD-101.md](../../tasks/AIAD-101.md) · Requirements: REQ-050, REQ-052, REQ-051 · Sprint: 0 (before Sprint 1) · Owner: IT Operations (external)

## Areas likely touched
- Entra ID (Code Invention directory)
- Values go to `/opt/stacks/aiad-<env>/.env` (`ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI`)

## Acceptance checks
- Redirect URIs `https://aiad-dev.code-invention.com/api/auth/callback` and the Staging URI exist; Production follows before Gate 4.
- The ID token emits only groups assigned to the app (no group overage).
- The group object IDs reach the Tech Lead for `aiad tenant-groups set` (task "roles from Entra groups").
- Orges Avdiu is in the Code Invention Management and Admin groups (requirements, Personas).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-16: IT Operations confirmed (2026-11-16): single-tenant app registration 'AIAD (Dev + Staging)' with the Dev and Staging callback URIs; the ID token carries only the groups assigned to the app (group IDs); 'AIAD Management - Code Invention' and 'AIAD Admin - Code Invention' exist and only their members can sign in; the Tech Lead is in both. Tenant ID, client ID and secret are only in the Dev and Staging .env. Production gets its own registration before go-live. The group object IDs are with the Tech Lead for 'aiad tenant-groups set' (AIAD-124).
- 2026-11-16: backlog -> done
- 2026-11-24 (orchestrator): IT Operations replaced the groups with AIAD-<Tenant>-<Role> (for example AIAD-CodeInvention-Management). The old groups are no longer assigned to the app (AIAD-257).
