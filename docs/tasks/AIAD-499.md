# AIAD-499: Asana workspace and project choice for step 3 of the connect dialog

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-091, REQ-076 · **Labels:** frontend · **Estimate:** M
**Risk:** risk:medium — A new dialog step that shows live lists of a source; no auth code. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-497
**Branch:** `feat/AIAD-499-asana-project-choice` off `development` · **Approx. changed lines:** 350
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
Step 3 of the connect dialog has an Asana choice: it shows the workspace, lists the projects of the workspace, and saves the selection. The step is not reachable from the page until AIAD-500 adds the Asana card.

## Context
- Design: `docs/architecture.md` §5.3 "Choose what to sync". The Jira choice is `frontend/src/features/data-sources/JiraChoice.tsx`; `SyncStep.tsx` selects the choice of a source. The builder decides if the Jira and the Asana choice share one component.
- API: `GET /api/admin/connectors/asana/workspaces`, `GET /api/admin/connectors/asana/projects?workspace=<ID>`, `PUT /api/admin/connectors/asana` with `workspaceGid` and `projects`.
- One workspace: the step uses it and shows its name. More than one: the Admin selects one first. Then the project list with a "Select all" control and a search field for more than 10 projects. "Next" needs at least one selected project.
- States: loading, an empty workspace ("AIAD found no project in this workspace." with "Refresh"), and a failed list with "Try again".
- A later change that removes a selected project uses the confirm step of REQ-091 (the text says that AIAD removes the projects and their tasks at the next reconciliation).
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-091`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The card, step 1 and "Manage" (AIAD-500).
- OAuth (AIAD-503).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an account with one workspace, when step 3 opens, then it shows the name of the workspace and the project list (REQ-098).
- [ ] Given an account with two workspaces, when step 3 opens, then the Admin selects a workspace first, and the list shows the projects of that workspace (REQ-098).
- [ ] Given more than 10 projects, then a search field filters the list by name, and "Select all" selects the projects that the list shows (REQ-091).
- [ ] Given no selected project, when the Admin selects "Next", then the step shows a message and stays (REQ-098).
- [ ] Given a saved selection that the Admin changes so that a project goes, then the confirm step shows before the save (REQ-091).
- [ ] Given a keyboard user, then each control is reachable, the list has a name for a screen reader, and the focus moves to the heading of the step (REQ-076).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, with a short list of the differences to the design system and why.
- [ ] The changed dialog or page is in the axe-core suite (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID in the Vitest or Playwright title (for example `REQ-098`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Run the full `npx vitest run` before the push, not only the changed folder.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-499 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
