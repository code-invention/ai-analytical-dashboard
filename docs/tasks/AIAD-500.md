# AIAD-500: Asana card, connect with an access token, Manage and the Asana name on the mapping screens

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-088, REQ-089, REQ-095, REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M
**Risk:** risk:medium — A new source on the Data sources page with an access token field; no auth code. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-497, AIAD-499
**Branch:** `feat/AIAD-500-asana-card-and-connect` off `development` · **Approx. changed lines:** 350
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The Data sources page shows the Asana card. An Admin connects Asana with a personal access token, selects the projects, starts the first import and manages the source. The mapping screens show the name "Asana".

## Context
- Design: `docs/architecture.md` §5.3 "The page".
- `frontend/src/features/data-sources/`: `api.ts` (`SourceId`), `DataSources.tsx` (`ORDER`: MOCO, TeamOS, Jira, Asana, HubSpot), `strings.ts` (name "Asana", kind "Work management", line "Imports projects and tasks."), `SourceLogo.tsx`, `connect.ts` (`SOURCE_FIELDS.asana = ['secret']`), `connect-strings.ts`, `sync-strings.ts` (the labels "Projects" and "Tasks"), `manage.ts` and `ManagePanel.tsx` ("Change what to sync" for Asana).
- Logo: `asana.svg` from `simple-icons`, the same origin as the Jira, HubSpot and Notion marks. Add a row to `frontend/src/assets/sources/README.md`. The page loads no logo from another server.
- Step 1 on the API key path: one field "Personal access token". Help text: where the Admin creates the token in Asana, that the token has all the rights of its user, and that "Connect with Asana" is the better way when it is available.
- Mapping screens: `frontend/src/features/mapping/strings.ts` and `SourceTag.tsx` get the name and the logo for the source `asana`.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-088`, `### REQ-089`, `### REQ-095`, `### REQ-017`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- "Connect with Asana" (AIAD-503).
- An Asana figure on a dashboard or in Client 360 (decision D1).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the Data sources page, then the Asana card shows between Jira and HubSpot with the logo, the kind "Work management" and, without access, the line "Imports projects and tasks." (REQ-098, REQ-088).
- [ ] Given step 1 for Asana, then it shows one token field with its help text, paste works, and "Show" shows the value (REQ-089, REQ-076).
- [ ] Given a passed test, then steps 3 and 4 work as for Jira: the project choice of AIAD-499, then the first import (REQ-098).
- [ ] Given a connected Asana source, then the card shows the counts for projects and tasks, and "Manage" offers "Change what to sync" (REQ-088, REQ-095).
- [ ] Given an Asana project on the project mapping screen, then its source tag says "Asana" with the Asana logo (REQ-017).
- [ ] Given the end-to-end test with a mocked API, then an Admin goes from "Connect" to "First import running" for Asana in Chromium and Firefox.
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-098`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/features/mapping`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-500 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
