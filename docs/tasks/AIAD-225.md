# AIAD-225: External: EW-Tec and futurebrains onboarding prerequisites (contact, sources, Entra groups, excluded pages)

**Story:** AIAD-97 · **Requirement IDs:** REQ-085, REQ-051, REQ-057 · **Labels:** devops · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Real data of a new tenant.
**Depends on:** AIAD-211
**Owner:** Tech Lead and IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`)

## Goal
Before each onboarding (no fixed date, OQ-44): a named contact (OQ-03), the source list (OQ-04), the B2B guests and "AIAD Management/Admin – <tenant>" groups (OQ-11), and the excluded-pages list (OQ-21).

## Context
- Files to change or add:
  - Onboarding checklist in the AIAD Admin area
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-085`, `### REQ-051`, `### REQ-057`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] The checklist for the tenant is complete before any real credential is saved (REQ-085).
- [ ] Confirmation: Admin completes the checklist; Tech Lead comment on this item.
