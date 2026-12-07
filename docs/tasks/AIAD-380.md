# AIAD-380: External: register the Notion public integration with one redirect URI per environment (Tech Lead and IT Operations)

**Story:** AIAD-361 · **Requirement IDs:** REQ-096 · **Labels:** devops · **Estimate:** S · **Sprint:** 2 (rank 328)
**Risk:** risk:high — Production config and app secrets of every environment. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-379
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
One Notion public integration of Code Invention exists with the redirect URIs of Dev, Staging and Production, and its client ID and client secret are in the environment file of each environment.

## Context
- OQ-57 a (Tech Lead 2026-12-07): one integration, one redirect URI per environment. The redirect path and the env var names come from the ADR-009 amendment.
- The Tech Lead registers the integration in Notion (capability: read content only). IT Operations puts the client ID and the client secret in `/opt/stacks/aiad-<env>/.env` for Dev, Staging and Production.

## Constraints
- No value in the repository, a ticket, a PR, a prompt or a log. The comment names the environments only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.

## Out of scope
- Code.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The Tech Lead comments on this item: "registered; secrets set on Dev, Staging, Production" (names only). Then the item moves to `done`.
- [ ] Item AIAD-380 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
