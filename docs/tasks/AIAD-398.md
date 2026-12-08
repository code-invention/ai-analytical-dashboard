# AIAD-398: Show the overview, success criteria and business value per TeamOS project on Client 360

**Story:** AIAD-42 · **Requirement IDs:** REQ-005, REQ-030, REQ-076, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2 (rank 2905.83; Tech Lead 2026-12-08, main session, moved from sprint 3)
**Risk:** risk:high — It stores page text that can name people and adds an Alembic migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-397
**Branch:** `feat/AIAD-398-teamos-page-sections` off `development` · **Approx. changed lines:** 390 (tests and screenshot spec included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), Client 360 gap that the Tech Lead raised on 2026-12-08. Split on 2026-12-08: the Team table is AIAD-399. Moved to sprint 2 on 2026-12-08 (Tech Lead 2026-12-08, main session: Client 360 shows the full TeamOS project details now; limits raised to 2,000 characters per section, with a "Show more" control).

## Goal
The TeamOS sync stores three text sections of each project page, at most 2,000 characters each: "Project Overview", "Success Criteria" and "Business Value / Why This Project Exists". Client 360 shows them in each project card, shortened to 4 lines, with a "Show more" button that shows the full text.

## Context
- After AIAD-397, `curated.v_client_360_teamos` has one row per TeamOS project with links and start date, and the API returns `teamos.projects[]`.
- **Layout (Tech Lead 2026-12-08, main session):** after AIAD-408, Client 360 shows a full-width "Projects" section below the hours chart, one card per project (`frontend/src/features/client360/ProjectsSection.tsx`). The TeamOS card in the 1/3 column is a summary only; do not add project details to it. Spec and reference for the reviewer: `docs/design/client360-projects.md` (rows "Text sections" and the "Show more" control). Board: 08 A.
- AIAD-397, AIAD-398 and AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/`, so they run one at a time: 408 → 397 → 398 → 399. Merge `origin/development` before review.
- A project page body has the sections "Project Overview", "Success Criteria", "Business Value / Why This Project Exists" and "Team" (the Team table is AIAD-399).
- **Source decision: read the page blocks during the TeamOS sync, not the knowledge index.**
  - The index (AIAD-145/276, `backend/src/aiad/knowledge/index_job.py`) holds plain-text chunks that split by size, not by heading. So a section cannot be cut out of it reliably.
  - The block-to-text code (`connector.py`, `_block_text`) reads `rich_text` only, so tables are not in the index (this matters for AIAD-399).
  - The index is for search (REQ-021). Client 360 needs small, structured and repeatable fields.
- Sync (`backend/src/aiad/connectors/teamos/connector.py`): for a project page that is not excluded and whose `last_edited_time` changed, read the block children (same pagination limit as `MAX_LIVE_BLOCK_PAGES`). Put the block reader in one small function, because AIAD-399 reuses it.
  - A section starts at a `heading_1|2|3` whose text equals "Project Overview" or "Success Criteria", or starts with "Business Value" (case-insensitive), and ends at the next heading.
  - Keep the text of paragraph and list blocks; keep each list item as one line that starts with "- ".
  - Cut each of the three sections to 2,000 characters (Tech Lead 2026-12-08; was 300 and 500), at a word boundary, with "…" (the "…" counts in the 2,000). A missing section gives null.
- Mapping and store: add `overview`, `success_criteria` and `business_value` to `PROJECT_FIELDS` and `map_project` (`mapping.py`). Update the module docstring: these three sections now enter; other page text and emails still do not. New columns `text NULL` on `core.project` (no database length limit; the connector enforces the 2,000 characters); new Alembic revision (the next free revision on `development` at build time; AIAD-377 and AIAD-404 also add migrations in sprint 2; one head only; check that `alembic heads` gives one head); drop and create `curated.v_client_360_teamos` with the three columns (keep the GRANT; the downgrade restores the AIAD-397 view).
- API and UI: add `overview`, `successCriteria` and `businessValue` to each project in `client360.py` and `docs/api/openapi.yaml`. In `frontend/src/features/client360/`, show them in each project card, after the links row of AIAD-397, in three columns under the headings "Overview", "Success criteria" and "Business value". Render the text as plain text (no HTML); keep the line breaks. A missing section is not shown; when all three are missing, the row is not shown.
- "Show more" control (spec: `docs/design/client360-projects.md`): each text shows at most 4 lines (CSS `line-clamp-4`; the full text stays in the DOM for screen readers). The button shows exactly when the clamped block overflows: `scrollHeight > clientHeight` on the `line-clamp-4` block, measured in the browser after render and again on every resize (a `ResizeObserver` on the block). So no text is ever hidden without a button, and a text that fits in 4 lines has no button. While the text is open, the button stays, so the user can close it. The button is a `<button type="button">` right after the block: text "Show more" or "Show less", `aria-expanded`, `aria-controls` = the id of the text block, accessible name "Show more of <section> of <project>" (or "Show less of …"). Tab reaches it; Enter and Space toggle it; the focus stays on the button. One small component (for example `ExpandableText.tsx`) for the three sections.
- Personal data: the sections are free text and can name people. Add the new columns to the §9 row "TeamOS page text" in `docs/architecture.md` (with the limit: at most 2,000 characters per section) and to `backend/tests/compliance/pii_columns.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`, `### REQ-057`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). Public repository: no real client, person, ID or URL.
- Never log page text.
- At most one extra Notion call sequence per changed project page (the block list); the request budget share (REQ-011) stays.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400, stop and tell the Orchestrator (split: backend and API first, UI with "Show more" second).
- Do not change a Tech Lead merge path. The `docs/architecture.md` §9 change is part of this PR.
- Design: follow the design system (`design:` in `project/project.yaml`); semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076); a status shows as text, never by colour only.

## Out of scope
- The Team table (AIAD-399). Any change to the knowledge index. The Projects section layout and the TeamOS summary card (AIAD-408).

## Done when
- [ ] Client 360 with the Projects section is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk reaches each "Show more" button, and Enter and Space open and close it (REQ-076).
- [ ] Given a project page with a "Project Overview" heading and 2,500 characters of text, when the sync runs, then `core.project.overview` holds at most 2,000 characters of that text, cut at a word boundary with "…" (REQ-005).
- [ ] Given "Success Criteria" with three list items and "Business Value / Why This Project Exists" with one paragraph, then both are stored, each at most 2,000 characters, and the list items are lines that start with "- " (REQ-005).
- [ ] Given a page without these sections, then the fields are null and Client 360 shows nothing for them (REQ-030).
- [ ] Given an excluded page, then nothing of it is fetched or stored (REQ-057).
- [ ] Given Client 360, then each project card in the Projects section shows the three sections as plain text; text such as `<script>` shows as text (REQ-030).
- [ ] Unit test (jsdom; set `scrollHeight` 200 and `clientHeight` 96 on the block): the "Show more" button shows with `aria-expanded="false"`; after a click the full text shows, the button reads "Show less" and has `aria-expanded="true"`. With `scrollHeight` equal to `clientHeight`, no button shows. After a resize that makes the block overflow (fire the `ResizeObserver` callback with new sizes), the button appears (REQ-030, REQ-076).
- [ ] Playwright test at 1280×800 and 1536×900 (real layout): a section of 1,500 characters shows a "Show more" button; a section of 60 characters shows none; and for every clamped block on the page, `scrollHeight > clientHeight` holds exactly when the block has a "Show more" button, so no text is hidden without a button (REQ-030, REQ-076).
- [ ] Screenshots: `frontend/e2e/screens/aiad-398.spec.ts` (reuse the synthetic Client 360 mock of `aiad-408.spec.ts`; add the three sections, one of them long) saves full-page PNGs of Client 360 at 1280×800 and 1536×900 (Chromium), once with every text shortened and once with one text open. Commit copies in `docs/design/screens/aiad-398/`. The PR body shows each PNG next to board 08 A with the element table of `docs/design/client360-projects.md`: "matches", "differs: <reason>" or "not yet: AIAD-<key>". No waiver.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-398.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-398 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
