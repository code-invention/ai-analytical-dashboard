# AIAD-376: Show the import result line and the Review clients page on the Data sources page

**Story:** AIAD-358 · **Requirement IDs:** REQ-093, REQ-030, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 326)
**Risk:** risk:medium — The UI starts a bulk creation of registry clients. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-375, AIAD-202, AIAD-348
**Branch:** `feat/AIAD-376-import-result-review-clients` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
After the first import, the card shows one result line, and an Admin creates the AIAD clients from TeamOS or HubSpot on a "Review clients" page with one main action. The Clients empty state links to it.

## Context
- Overview data: `GET /api/admin/connectors` (`firstImport` with end time and counts; AIAD-201). Review API: `GET /api/admin/registry/clients/review?source=`, `POST /api/admin/registry/clients/from-source`.
- Card result line: "Import finished on 8 Dec at 19:42: 1,234 time entries, 56 people, 78 absences." (Europe/Berlin, en number format). A failed import: "Sync failed", the cause message and "Try again" (`POST /api/admin/connectors/{source}/sync` `{kind: "backfill"}`; the run continues from the checkpoint, REQ-007).
- When the source has unlinked client records, the card offers "Review clients (<n>)", which opens the route `/admin/data-sources/$source/review-clients`. A route (not a dialog) so that the Clients empty state and the onboarding checklist can link to it.
- Review page: the records by name with checkboxes; groups with the hint that the names look alike and that AIAD creates one client and suggests the others as links; "Looks like the client <name>" hints; one main action "Create clients from <source>"; the result as a toast and a summary ("AIAD created 10 clients. 2 records did not change.").
- Acceptance example (anonymised from the AIAD-327 case): "Example Client GmbH" and "Example-Client GmbH" show as one group, with only the first selected.
- Clients empty state (`frontend/src/routes/clients/index.tsx`, `frontend/src/features/client360/strings.ts`, after AIAD-348): for an Admin, add the link to the Data sources page (REQ-030).
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-093`, `### REQ-030`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The page shows client names only, no other business record (REQ-087).
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The client mapping screen (AIAD-191).
- The standard dashboards line (its own task).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a finished import, then the card shows the result line with the end time and counts (REQ-093).
- [ ] Given a failed import, then "Sync failed", the cause and "Try again" show (REQ-093).
- [ ] Given the anonymised example, then the page groups the two records with the hint and only the first is selected (REQ-093).
- [ ] Given the main action, then the result summary shows the API counts (REQ-093).
- [ ] Given no registry client and an Admin, then the Clients empty state links to the Data sources page; for a non-Admin it shows no link (REQ-030).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-093")`, or `REQ-093` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/routes/clients`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-376 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
