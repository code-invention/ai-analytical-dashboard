# AIAD-219: External: IT Operations endpoint security review before Gate 4 (OQ-38)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064, REQ-068 · **Labels:** qa · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Production security sign-off.
**Depends on:** AIAD-218, AIAD-216
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
IT Operations (Eshref Shala) reviews TLS, headers, open ports (external scan shows only 80 and 443), routes without auth, the SSH set-up and the OWASP checklist results; high or critical findings block Gate 4.

## Context
- Files to change or add:
  - `docs/security/review-pack.md` (results section)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`, `### REQ-068`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] No open high or critical finding at Gate 4 (REQ-064).
- [ ] External port scan shows only 80 and 443; Dev and Staging refuse connections from outside the office and VPN (REQ-068).
- [ ] Confirmation: IT Operations comment on this item with the result.
