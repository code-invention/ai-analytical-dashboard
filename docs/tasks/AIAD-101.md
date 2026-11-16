# AIAD-101: External: Entra app registration and Code Invention AIAD groups

**Story:** AIAD-62 · **Requirement IDs:** REQ-050, REQ-052, REQ-051 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Authentication configuration.
**Depends on:** none
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
IT Operations creates the single-tenant app registration (one redirect URI per environment) and the groups "AIAD Management – Code Invention" and "AIAD Admin – Code Invention" before the Sprint 1 login task needs them.

## Context
- Files to change or add:
  - Entra ID (Code Invention directory)
  - Values go to `/opt/stacks/aiad-<env>/.env` (`ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI`)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-050`, `### REQ-052`, `### REQ-051`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [x] Redirect URIs `https://aiad-dev.code-invention.com/api/auth/callback` and the Staging URI exist. Production gets its own app registration before Gate 4 (tracked in AIAD-216).
- [x] The ID token emits only groups assigned to the app (no group overage).
- [x] The group object IDs reach the Tech Lead for `aiad tenant-groups set` (task "roles from Entra groups").
- [x] Orges Avdiu is in the Code Invention Management and Admin groups (requirements, Personas).
- [x] Confirmation: IT Operations confirmed by e-mail to the Tech Lead on 2026-11-16; the Orchestrator recorded it in the item log.
