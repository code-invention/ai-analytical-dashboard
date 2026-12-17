# AIAD-508: Jira OAuth in the dialog: site choice and sign-in texts

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-089, REQ-076 · **Labels:** frontend · **Estimate:** S
**Risk:** risk:high — Part of the OAuth flow (return handling and the choice of the Jira site). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-507, AIAD-494
**Branch:** `feat/AIAD-508-connect-with-jira` off `development` · **Approx. changed lines:** 150
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An Admin connects Jira with "Connect with Jira": sign in, approve the site, done. When the access covers two or more sites, step 2 asks for the site first. The Admin types no site address, no email and no token.

## Context
- API: `GET /api/admin/connectors/jira/sites` (ID and address), `PUT /api/admin/connectors/jira` with `cloudId`.
- Step 2: with one site, the step shows its address and runs the test. With two or more sites and no stored site, the step shows the site choice, then runs the test.
- Help text of step 1: the text of decision D2, and a sentence that the Atlassian page shows a note that Atlassian did not review the app.
- Texts: "Connect with Jira", "You stopped the Jira connection. AIAD saved nothing.", the failed text, "The Jira access ended. Connect Jira again."
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-089`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- A change of the Jira project choice in step 3.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an environment with the Jira app settings, then step 1 for Jira offers "Connect with Jira" first and "Use an API key instead", and the help text has the two sentences (REQ-097, REQ-089).
- [ ] Given a return with one site, then step 2 shows the address of the site and runs the test (REQ-097).
- [ ] Given a return with two sites, then step 2 shows the choice, saves the selected site and then runs the test (REQ-097).
- [ ] Given the site choice, then a keyboard user reaches each option, and the focus moves to the heading of the step (REQ-076).
- [ ] Given the API key path, then the three fields of today show, and their tests pass with no change in their expectations (REQ-089).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-097`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-508 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
