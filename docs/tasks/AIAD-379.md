# AIAD-379: Amend ADR-009 for OAuth: token storage, refresh, state and the data flow (solution-architect)

**Story:** AIAD-361 · **Requirement IDs:** REQ-096, REQ-097, REQ-002, REQ-068 · **Labels:** docs · **Estimate:** S · **Sprint:** 2 (rank 327)
**Risk:** risk:high — Auth and secret storage design. `project/decisions/` is a Tech Lead merge path: the Tech Lead merges this PR in person. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-379-adr-009-oauth-tokens` off `development` · **Approx. changed lines:** 150
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An approved amendment of ADR-009 says how AIAD stores, refreshes and revokes OAuth tokens and how the OAuth data flow runs, so that the Notion OAuth build can start.

## Context
- ADR-009 (`project/decisions/`) covers the encrypted storage of API keys (`app.connector_credential`, `CREDENTIALS_ENCRYPTION_KEY`). Design sketch: docs/architecture.md §5.2 "Data sources page" ("Notion OAuth"), REQ-096, REQ-097, OQ-52 a, OQ-57 a.
- The amendment decides: where the access and refresh tokens live (for example a `kind` in `app.connector_credential`) and how they are encrypted; the expiry and the refresh (who refreshes, when, what happens when a refresh fails: the card shows "Sync failed" with "the Notion access ended"); the `state` store (single use, bound to session and tenant, 10 minutes); the redirect URI per environment as a pattern with placeholders (for example `https://<environment host>/api/admin/connectors/teamos/oauth/callback`); the env var names of the client ID and secret (app secrets in the environment file, IT Operations); the capabilities that AIAD asks for (read content only); what AIAD stores from the token response (no person data beyond what it needs; update the PII inventory if needed); revocation; a sequence diagram of the flow.
- Use the `write-adr` skill and the template `templates/adr.md`. Status `proposed` until the Tech Lead approves.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-096`, `### REQ-097`, `### REQ-002`, `### REQ-068`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Only the solution-architect writes it. The PR changes `project/decisions/` and, if needed, `docs/architecture.md` only.
- No real host names: placeholders only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Code.
- The Jira and HubSpot apps (REQ-097, deferred), except one line on how the same pattern applies.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] The amendment PR is open, names every decision above, and links REQ-096 and REQ-097.
- [ ] The Tech Lead approves and merges it (Tech Lead merge path). Then this item moves to `done`, and the Notion OAuth task can be promoted.
- [ ] Item AIAD-379 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
