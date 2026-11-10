# AIAD-99: External: create the GitHub bot account for agent PRs (OQ-31)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Production protection on GitHub Free depends on who can write to the repository (ADR-010).
**Depends on:** none
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
A dedicated GitHub bot account opens the agent PRs, so that the Tech Lead (`orges-ci`) can approve `risk:high` PRs. Due before Gate 3 / Sprint 1.

## Context
- Files to change or add:
  - GitHub organisation `code-invention` settings (no repository file)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] The bot account exists, has write access to `code-invention/ai-analytical-dashboard` only, and has a token without the `workflows` scope (ADR-010).
- [ ] Agents open PRs as the bot; the Tech Lead can approve them.
- [ ] Repository write access is limited to the Tech Lead and the bot (Gate 2 decision 1).
- [ ] Confirmation: Tech Lead records "bot account ready" as a comment on this item.
