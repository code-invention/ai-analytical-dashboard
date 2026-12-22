# AIAD-506: External: register the Atlassian OAuth 2.0 app and set its app secrets in each environment (Tech Lead and IT Operations)

**Story:** AIAD-362 · **Requirement IDs:** REQ-097 · **Labels:** devops · **Estimate:** S
**Risk:** risk:high — App secrets of every environment. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-511
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
One Atlassian OAuth 2.0 (3LO) app of Code Invention exists with the callback URL of each environment, and its client ID and client secret are in the environment file of each environment.

## Context
- Atlassian developer console, OAuth 2.0 (3LO). Scopes: `read:jira-work`, `read:jira-user`, `read:board-scope:jira-software`, `read:sprint:jira-software`, `read:project:jira`, `offline_access`. AIAD-507 confirms if one app can hold classic and granular scopes; if it cannot, the app uses granular read scopes for all calls.
- Sharing (distribution) on. No review is necessary. The approval page then says that Atlassian did not review the app; the help text prepares the Admin for this.
- Callback URL of each environment: `https://<environment host>/api/admin/connectors/jira/oauth/callback`.
- IT Operations puts `JIRA_OAUTH_CLIENT_ID`, `JIRA_OAUTH_CLIENT_SECRET` and `JIRA_OAUTH_REDIRECT_URI` in `/opt/stacks/aiad-<env>/.env`. A person adds the three names to `deploy/.env.example`.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.

## Constraints
- No value in the repository, a ticket, a PR, a prompt or a log. The comment names the environments only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.

## Out of scope
- Code.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The Tech Lead comments on this item: "registered; secrets set on Dev" (names only). Then the item moves to `done`.
- [ ] Item AIAD-506 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
