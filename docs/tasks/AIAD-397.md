# AIAD-397: Sync the TeamOS project link properties and show them per project on Client 360

**Story:** AIAD-17 · **Requirement IDs:** REQ-005, REQ-030, REQ-076, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2 (rank 2905.82; Tech Lead 2026-12-08, main session, moved from sprint 3)
**Risk:** risk:high — It changes the TeamOS sync mapping and adds an Alembic migration (new columns). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-396 (done), AIAD-408 (the Projects section that this task fills)
**Branch:** `feat/AIAD-397-teamos-project-links` off `development` · **Approx. changed lines:** 370 (tests and screenshot spec included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), Client 360 gap that the Tech Lead raised on 2026-12-08. Moved to sprint 2 on 2026-12-08 (Tech Lead 2026-12-08, main session: Client 360 shows the full TeamOS project details now).

## Goal
The TeamOS sync stores the start date and seven link properties of each project row. Client 360 shows them per project. A link shows only when its URL is http or https.

## Context
- After AIAD-396, `curated.v_client_360_teamos` has one row per TeamOS project of a client, and `GET /api/clients/{clientId}/360` returns `teamos.projects[]`.
- **Layout (Tech Lead 2026-12-08, main session):** after AIAD-408, Client 360 shows a full-width "Projects" section below the hours chart, one card per project (`frontend/src/features/client360/ProjectsSection.tsx`). The TeamOS card in the 1/3 column is a summary only; do not add project details to it. Spec and reference for the reviewer: `docs/design/client360-projects.md` (rows "Meta line" and "Links row"). Board: 08 A.
- AIAD-397, AIAD-398 and AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/`, so they run one at a time: 408 → 397 → 398 → 399. Merge `origin/development` before review.
- Project row properties (TeamOS "Projects" database): `Start Date` (date), `PRD`, `Figma Design`, `GitHub Backend`, `GitHub Frontend`, `Project Board`, `Project Shared Folder` (SharePoint), `Teams Channel`. The property type can be `url`, `rich_text` (take the first `href`, else the text) or `files` (take the first `external.url`).
- Mapping (`backend/src/aiad/connectors/teamos/mapping.py`): `map_project` and `PROJECT_FIELDS` (about line 17) sync only name, client_ids, status, team_ids, roles and last_edited. Add `start_date` (ISO date of `date.start`) and `links`: an object with the fixed keys `prd, figma, githubBackend, githubFrontend, board, sharedFolder, teamsChannel`. Keep a value only when it parses as an absolute `http` or `https` URL with a host and is at most 2048 characters; else store null. Property names are fixed constants (YAGNI: no config).
- Store (`backend/src/aiad/model/core.py` `Project`; `core_mapping.py`, the project upsert about line 152): new columns `start_date date NULL` and `links jsonb NULL`. New Alembic revision: the next free revision on `development` at build time (AIAD-377 and AIAD-404 also add migrations in sprint 2; one head only; check that `alembic heads` gives one head). In the same revision drop and create `curated.v_client_360_teamos` with `start_date` and `links` added (keep the GRANT; the downgrade restores the AIAD-396 view).
- API (`backend/src/aiad/dashboards/client360.py`): add `startDate` and `links` to each project. Check the URL scheme again before the response (defence in depth). Update `docs/api/openapi.yaml` (`Client360`).
- UI (`frontend/src/features/client360/`): in each project card, "Started <date>" in the meta line before "edited <date>", and a links row after the meta line with one link per non-null URL, with the labels "PRD", "Figma", "GitHub backend", "GitHub frontend", "Board", "Shared folder", "Teams channel". Use `safeHref`, `target="_blank"`, `rel="noopener noreferrer"`, and an accessible name such as "Open PRD of <project> (new tab)".
- Existing rows get the new fields only after their page changes or a full sync. Say in the PR how the Orchestrator fills them on Dev (a backfill from the Data sources API or the `aiad` CLI).
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). Public repository: no real client, person, host, ID or URL. Use `https://example.com/...`, `https://github.com/example-org/...`, `https://example.sharepoint.com/...`.
- A personal OneDrive link (`<tenant>-my.sharepoint.com/personal/<name>...`) holds a person's name in the path. The mapper drops such links (Done when: a test with a `-my.sharepoint.com/personal/` URL stores no link). Do not store any other free-text property.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400, stop and tell the Orchestrator (split: backend first, UI second).
- No new runtime dependency (use `urllib.parse`). Do not change a Tech Lead merge path.
- Design: follow the design system (`design:` in `project/project.yaml`); semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076); a status shows as text, never by colour only.

## Out of scope
- Page sections (AIAD-398) and team table (AIAD-399). A config for other property names. The Projects section layout and the TeamOS summary card (AIAD-408).

## Done when
- [ ] Client 360 with the Projects section is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through the new links passes (REQ-076).
- [ ] Given a project row with all eight properties, when the sync runs, then `core.project` holds the start date and the seven links (REQ-005).
- [ ] Given a link value `javascript:alert(1)`, `file:///x`, `ftp://x` or plain text, then that link is null in `core.project` and no link shows on Client 360 (REQ-005, REQ-030).
- [ ] Given each property type (`url`, `rich_text`, `files`), then the mapper reads the URL (REQ-005).
- [ ] Given a link `https://<tenant>-my.sharepoint.com/personal/<name>/...`, then that link is null in `core.project` (REQ-077).
- [ ] Given Client 360, then each project card in the Projects section shows "Started <date>" in its meta line and one labelled link per stored URL in its links row, and none for a null value (REQ-030).
- [ ] Screenshots: `frontend/e2e/screens/aiad-397.spec.ts` (reuse the synthetic Client 360 mock of `aiad-408.spec.ts`; add start dates and links) saves full-page PNGs of Client 360 at 1280×800 and 1536×900 (Chromium) for a client with two projects (one with every link, one without links). Commit copies in `docs/design/screens/aiad-397/`. The PR body shows each PNG next to board 08 A with the element table of `docs/design/client360-projects.md`: "matches", "differs: <reason>" or "not yet: AIAD-<key>". No waiver.
- [ ] Given `alembic downgrade -1`, then the columns and the AIAD-396 view are back.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos tests/api/test_client360.py && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-397.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-397 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
