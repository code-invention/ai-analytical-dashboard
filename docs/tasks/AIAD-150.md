# AIAD-150: External: management delivers the question set and approves the metric definitions by the end of Sprint 1

**Story:** AIAD-32 · **Requirement IDs:** REQ-020, REQ-080 · **Labels:** qa · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low — No code; business input.
**Depends on:** none
**Owner:** Management (COO) (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
The COO delivers the Code Invention question set with expected answers (stored only in the Staging database, ADR-013) and approves the nine metric definitions in the metrics screen.

## Context
- Files to change or add:
  - AIAD metrics screen (Staging); `app.eval_case` on Staging (management set task)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-020`, `### REQ-080`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] The question set exists by the end of Sprint 1.
- [ ] Each metric has an approved version or a recorded "draft" decision.
- [ ] Confirmation: Tech Lead comment on this item.
