# AIAD-188: External: Tech Lead decides after Sprint 1 whether the Claude and GitHub connectors ship

**Story:** AIAD-56 · **Requirement IDs:** REQ-044, REQ-045 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — No code; scope decision.
**Depends on:** none
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The Tech Lead decides go or no-go for REQ-044 and REQ-045 (Could) and the data grain and fields (OQ-29); access must exist by Sprint 2.

## Context
- Files to change or add:
  - Decision recorded as a comment on this item and in `docs/open-questions.md` OQ-29
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-044`, `### REQ-045`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] Go: the two connector tasks move to `ready`. No-go: they stay in backlog and a change request moves the criteria to "Deferred".
- [ ] Confirmation: Tech Lead comment on this item.
