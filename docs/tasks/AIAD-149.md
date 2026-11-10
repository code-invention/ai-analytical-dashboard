# AIAD-149: External: IT Operations memory review after the first Sprint 1 backfill (Gate 2 decision 1)

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-073 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Production infrastructure sizing.
**Depends on:** AIAD-137
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`)

## Goal
IT Operations reviews CPU and memory of the shared VM after the first real backfill and decides whether Production stays on the shared VM with its memory reservation or moves to its own VM before go-live.

## Context
- Files to change or add:
  - VM metrics; result recorded as a comment on this item and, if the limits change, in `deploy/README.md`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`, `### REQ-073`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] The decision and the new limits (if any) are recorded before Sprint 3 starts.
- [ ] Confirmation: IT Operations comment on this item.
