# AIAD-408: Move the TeamOS projects of Client 360 into a full-width Projects section and reduce the TeamOS card to a summary

**Story:** AIAD-42 · **Requirement IDs:** REQ-030, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 2905.81; Tech Lead 2026-12-08, main session)
**Risk:** risk:low — Presentation only. The Client 360 API and its data do not change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-396 (done)
**Branch:** `feat/AIAD-408-client360-projects-section` off `development` · **Approx. changed lines:** 220 (tests and screenshot spec included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), Tech Lead decision 2026-12-08 (main session): Client 360 shows the full TeamOS project details in sprint 2, in a full-width "Projects" section below the hours chart.

## Goal
Client 360 shows the TeamOS projects of a client in a full-width "Projects" section below the hours chart, one card per project. The TeamOS card in the 1/3 column becomes a summary: the project count, the count per status and a link to the Projects section. AIAD-397, AIAD-398 and AIAD-399 then add their parts to the project card.

## Context
- Design spec (the reference for the reviewer): `docs/design/client360-projects.md`. Board: 08 A · SaaS dashboard (`docs/design/boards/08-dashboard-templates-a-e.png`). Read the spec first. This task builds: the page order, the TeamOS summary card, the Projects section header, and the project card header and meta line (name, status, edited date). It does not build the links row, the text sections or the team table.
- Current state (after AIAD-396): `frontend/src/features/client360/Client360View.tsx` renders a 2/3 + 1/3 row (about line 130): the hours chart (`SectionCard className="col-span-2"`) and the TeamOS `SectionCard` (about line 143). The TeamOS card lists `t.projects` with the name as a link (`safeHref`, `cs.openLink`), `cs.projectStatus` and `cs.edited`. Data: `useClient360` in `api.ts` (`teamos.projects[]`: `projectId`, `name`, `status`, `url`, `lastEditedAt`). Strings: `strings.ts` (`teamosTitle`, `teamosEmpty`, `projectStatus`, `openLink`, `edited`). `SectionCard.tsx` handles `ok` and `no_linked_record`.
- New layout:
  - TeamOS card (1/3): keep the title, the source tag, the empty text (`teamosEmpty`) and the unlinked state. For one or more projects, show "<n> projects", one row per status (status text left, count right, mono; sorted by count, then by name; a null status counts as "No status"), and the link "See all projects" (`href="#client-projects"`).
  - Projects section: a new component `ProjectsSection.tsx` right after the 2/3 + 1/3 row and before the deals card. Render it only when `teamos.status === 'ok'` and `projects.length > 0`. `<section id="client-projects" aria-labelledby="client-projects-title">`, `h2` "Projects", meta "<n> from TeamOS". One design-system card per project, one column, `gap-6`. Card header: `h3` with the project name as the link of AIAD-396 (same accessible name "Open <project> in TeamOS"; plain text when `safeHref` returns null), status Badge with text "Status: <status>", meta line "edited <date>".
  - Give the card body an empty slot after the meta line, so that AIAD-397 to AIAD-399 add their parts without a new layout change (for example a `children` area in a `ProjectCard` component; keep it simple, no plug-in mechanism).
- Tests to update: `client360.test.tsx` (about line 112 reads the region "TeamOS projects"; the project list moves to the region "Projects"), `frontend/e2e/a11y.spec.ts` (the test about line 152 looks for the links in the region "TeamOS projects"; change it to the region "Projects"). Screenshot helper: `frontend/e2e/support/screens.ts` (`saveScreens`, `checkAxe`); copy the API mock from `frontend/e2e/screens/aiad-318.spec.ts`.
- Read first: `CLAUDE.md`, `project/project.yaml` (`design:`); the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-030`, `### REQ-076`.

## Constraints
- Synthetic data only (ADR-008). Public repository: no real client, person, ID or URL.
- No API or backend change. No new dependency.
- Design system: semantic tokens only; status as text, never colour only; WCAG 2.1 AA (REQ-076).
- One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- Start date and links (AIAD-397), text sections and "Show more" (AIAD-398), team table (AIAD-399). Any change to the hours, deals or delivery cards.

## Done when
- [ ] Given a client with two TeamOS projects, when Client 360 opens, then the Projects section below the hours chart has one card per project with name, status and edited date, and the project name links to the project page (REQ-030).
- [ ] Given the same client, then the TeamOS card shows "2 projects", one row per status with its count and the link "See all projects" to `#client-projects`, and no project list (REQ-030).
- [ ] Given a linked client without projects, or an unlinked client, then the TeamOS card keeps the AIAD-396 texts and the page has no Projects section (REQ-030).
- [ ] Client 360 is in the axe-core suite of AIAD-187 with 0 serious or critical violations; a keyboard-only walk reaches the "See all projects" link and every project link in page order (REQ-076).
- [ ] Screenshots: `frontend/e2e/screens/aiad-408.spec.ts` saves full-page PNGs of Client 360 at 1280×800 and 1536×900 (Chromium) for a client with two projects and for a client with no project (`saveScreens` writes them to `frontend/test-results/screens/`; commit copies in `docs/design/screens/aiad-408/`). The PR body shows each PNG next to board 08 A with the element table of `docs/design/client360-projects.md`: "matches", "differs: <reason>" or "not yet: AIAD-<key>". No waiver.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-408.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-408 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
