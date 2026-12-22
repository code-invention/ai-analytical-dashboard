# AIAD-502: External: register the Asana app and set its app secrets in each environment (Tech Lead and IT Operations)

**Story:** AIAD-489 · **Requirement IDs:** REQ-099 · **Labels:** devops · **Estimate:** S
**Risk:** risk:high — App secrets of every environment. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-511
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
One Asana app of Code Invention exists with the redirect URL of each environment, and its client ID and client secret are in the environment file of each environment.

## Context
- Asana developer console. Scopes: `workspaces:read`, `projects:read`, `tasks:read`. Distribution: "Any workspace". Asana does no review for this.
- Redirect URL of each environment: `https://<environment host>/api/admin/connectors/asana/oauth/callback`. If Asana allows only one redirect URL for an app, register one app for each environment and say so in the comment.
- IT Operations puts `ASANA_OAUTH_CLIENT_ID`, `ASANA_OAUTH_CLIENT_SECRET` and `ASANA_OAUTH_REDIRECT_URI` in `/opt/stacks/aiad-<env>/.env`. A person adds the three names to `deploy/.env.example` (agents cannot read `.env` files).
- Only Dev exists today. Staging and Production get the values when they exist.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-099`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.

## Constraints
- No value in the repository, a ticket, a PR, a prompt or a log. The comment names the environments only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.

## Out of scope
- Code.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The Tech Lead comments on this item: "registered; secrets set on Dev" (names only). Then the item moves to `done`.
- [ ] Item AIAD-502 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
