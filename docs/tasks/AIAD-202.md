# AIAD-202: Build the Data sources page: Admin sidebar entry, route and one card per source

**Story:** AIAD-364 · **Requirement IDs:** REQ-087, REQ-088, REQ-058, REQ-053, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 319)
**Risk:** risk:medium — Admin-only page and route guard; it shows connector status, no secret. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-201
**Branch:** `feat/AIAD-202-data-sources-page` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin opens "Data sources" from the sidebar and sees one card each for MOCO, TeamOS, Jira and HubSpot with the status, the last successful sync, the record counts and the first-import state. A non-Admin sees no entry and gets the no-access page.

## Context
- Scope changed by the Tech Lead decision of 2026-12-07: the old "Admin connectors screen" (credentials form, filters, sync overview) becomes the Data sources page (REQ-087 to REQ-095). The connect dialog, the steps, the result line and the Manage panel are their own tasks.
- Sidebar: `frontend/src/components/shell/nav.ts` (`navItems`, `visible: (user) => !!user?.roles.includes('admin')`), label "Data sources", a lucide icon; `crumbsFor` gets the route. Route: `frontend/src/routes/admin/data-sources.tsx` (TanStack Router file route); a non-Admin gets `NoAccessPage` (`frontend/src/components/NoAccessPage.tsx`), and the API answers 403 already.
- Feature folder `frontend/src/features/data-sources/` with `api.ts` (`GET /api/admin/connectors`, query key per tenant), `SourceCard.tsx`, `strings.ts`. Use `components/ui/card.tsx`, `badge.tsx`, `skeleton.tsx`, `error-state.tsx`.
- Card content (REQ-088): name; status badge with text and icon ("Not connected", "Connected", "Sync failed"); "Sync paused" text when `paused`; the cause message when `sync_failed`; "Last sync: <date time Europe/Berlin>" or "Not synced yet"; the counts line ("1,234 time entries · 56 people · 78 absences", en format, display names per entity); "First import scheduled for <time>" or "First import running"; the action button "Connect" or "Manage". A card shows a button only when the page passes a handler for it: the dialog task passes "Connect", the Manage panel task passes "Manage".
- Page states from board 06: skeleton cards while loading, the error state with "Try again".
- Design: docs/architecture.md §5.2 "Data sources page" ("Frontend"); board 10 template C (Settings → Integrations) for the page layout.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-087`, `### REQ-088`, `### REQ-058`, `### REQ-053`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The page shows no business record (REQ-087, REQ-053).
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The onboarding checklist block on the page (AIAD-212, sprint 3).
- The connect dialog, the result line and "Manage".
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an Admin, then the sidebar shows "Data sources" and it opens the page; given a Management-only user, then no entry shows, and the route shows the no-access page (REQ-087).
- [ ] Given the overview fixtures for each status, then each card shows the matching text, icon, last sync and counts (REQ-088).
- [ ] Given a scheduled or running first import, then the card says so (REQ-088).
- [ ] Given a failed API call, then the error state with "Try again" shows (REQ-088).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-087")`, or `REQ-087` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/components/shell`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-202 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
