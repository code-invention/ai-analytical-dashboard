# AIAD-494: Show "Connect with <provider>" in step 1 for every source with OAuth

**Story:** AIAD-362 · **Requirement IDs:** REQ-089, REQ-096, REQ-097, REQ-099, REQ-076 · **Labels:** frontend · **Estimate:** S
**Risk:** risk:high — Part of the OAuth flow (redirect and return handling). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-492
**Branch:** `feat/AIAD-494-connect-with-provider` off `development` · **Approx. changed lines:** 150
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
Step 1 of the connect dialog offers "Connect with <provider>" first and "Use an API key instead" second, for each source that the overview marks with `oauthAvailable`. The link, the texts and the return states come from the source.

## Context
- Today: `frontend/src/features/data-sources/ConnectDialog.tsx` shows the sign-in button for TeamOS only, with a fixed link. Tests: `connect-notion.test.tsx`. Texts: `connect-strings.ts`.
- Start: a full-page navigation to `GET /api/admin/connectors/<source>/oauth/start`. Return: `/admin/data-sources?connect=<source>&step=2`, or `…&step=1&oauth=stopped`, or `…&step=1&oauth=failed`.
- Help text for Asana, Jira and HubSpot (decision D2): "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." The TeamOS help text does not change.
- Return texts name the provider: "You stopped the <provider> connection. AIAD saved nothing." and, for `failed`, that the connection did not work and that AIAD saved nothing.
- `oauthAvailable` of Jira and HubSpot is false until the provider is enabled in the code (AIAD-507, AIAD-505) and its app settings exist (AIAD-506, AIAD-504), so their button does not show in a real environment before that. The tests set `oauthAvailable` in the mocked overview.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-089`, `### REQ-096`, `### REQ-097`, `### REQ-099`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. They set the brand (colours, fonts, tone). Use the shared components and the semantic tokens of the design system in `frontend/src/components/ui/`: no raw hex colour, font or arbitrary spacing. Never write `#` plus 3 to 8 hex digits in frontend source, also not in a comment (`src/design-tokens.test.ts`).
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field) (OQ-55 a). A status shows as text and a dot, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in the feature `strings.ts` files, English, ASD-STE100 (short sentences, active voice). The PR body shows each new text for review.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Tech Lead.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The Asana source in the dialog (AIAD-500, AIAD-503).
- The Jira site choice (AIAD-508).
- A new step or a change of steps 2 to 4.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given TeamOS step 1, then it looks and works as before: the tests of `connect-notion.test.tsx` pass with no change in their expectations (REQ-096).
- [ ] Given a source with `oauthAvailable` true, then "Connect with <provider>" shows first, "Use an API key instead" shows the key fields, and the button goes to the start route of that source (REQ-089, REQ-097, REQ-099).
- [ ] Given a source with `oauthAvailable` false, then step 1 shows the key fields only (REQ-089).
- [ ] Given the return `oauth=stopped` or `oauth=failed`, then step 1 shows the text of that state with the name of the provider, and the focus goes to that text (REQ-096, REQ-076).
- [ ] Given Jira or HubSpot with `oauthAvailable` true, then the help text is the text of decision D2 (REQ-097).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-089`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-494 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
