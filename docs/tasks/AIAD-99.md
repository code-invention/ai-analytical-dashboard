# AIAD-99: External: create the restricted agent token (OQ-31, ADR-014)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Production protection on GitHub Free depends on what the agent credentials can do (ADR-010, ADR-014).
**Depends on:** none
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
Agents use a restricted fine-grained token of `orges-ci` instead of the full login, so that they cannot start or change workflows and the `deploy-prod.yml` actor guard has effect (ADR-014, ADR-010). There is no bot account. Due before Sprint 1.

## Context
- Files to change or add:
  - GitHub settings of `orges-ci` (fine-grained token) and the agent environment (no repository file)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] A fine-grained token of `orges-ci` exists for the repository `code-invention/ai-analytical-dashboard` only: Contents, Pull requests and Issues read and write; Actions, Checks, Commit statuses and Metadata read; Workflows no access; expiry 90 days or less (ADR-014).
- [ ] The agent environment uses this token for `gh` and `git push` (for example `GH_TOKEN`), not the full `orges-ci` login. The token is not in the repository.
- [ ] Repository write access is limited to the Tech Lead (Gate 2 decision 1, ADR-010).
- [ ] Confirmation: Tech Lead records "agent token ready" as a comment on this item.
