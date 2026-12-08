# AIAD-398: Show the overview, success criteria and business value per TeamOS project on Client 360

**Story:** AIAD-42 · **Requirement IDs:** REQ-005, REQ-030, REQ-076, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 3 (rank 4060)
**Risk:** risk:high — It stores page text that can name people and adds an Alembic migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-397
**Branch:** `feat/AIAD-398-teamos-page-sections` off `development` · **Approx. changed lines:** 340 (tests included)
**Planned:** 2026-12-08 (planner), Client 360 gap that the Tech Lead raised on 2026-12-08. Split on 2026-12-08: the Team table is AIAD-399.

## Goal
The TeamOS sync stores three short text sections of each project page: "Project Overview", "Success Criteria" and "Business Value / Why This Project Exists". Client 360 shows them per project.

## Context
- After AIAD-397, `curated.v_client_360_teamos` has one row per TeamOS project with links and start date, and the API returns `teamos.projects[]`.
- A project page body has the sections "Project Overview", "Success Criteria", "Business Value / Why This Project Exists" and "Team" (the Team table is AIAD-399).
- **Source decision: read the page blocks during the TeamOS sync, not the knowledge index.**
  - The index (AIAD-145/276, `backend/src/aiad/knowledge/index_job.py`) holds plain-text chunks that split by size, not by heading. So a section cannot be cut out of it reliably.
  - The block-to-text code (`connector.py`, `_block_text`) reads `rich_text` only, so tables are not in the index (this matters for AIAD-399).
  - The index is for search (REQ-021). Client 360 needs small, structured and repeatable fields.
- Sync (`backend/src/aiad/connectors/teamos/connector.py`): for a project page that is not excluded and whose `last_edited_time` changed, read the block children (same pagination limit as `MAX_LIVE_BLOCK_PAGES`). Put the block reader in one small function, because AIAD-399 reuses it.
  - A section starts at a `heading_1|2|3` whose text equals "Project Overview" or "Success Criteria", or starts with "Business Value" (case-insensitive), and ends at the next heading.
  - Keep the text of paragraph and list blocks; keep each list item as one line that starts with "- ".
  - Cut the overview to 300 characters and each of the other two to 500 characters, at a word boundary, with "…". A missing section gives null.
- Mapping and store: add `overview`, `success_criteria` and `business_value` to `PROJECT_FIELDS` and `map_project` (`mapping.py`). Update the module docstring: these three sections now enter; other page text and emails still do not. New columns `text NULL` on `core.project`; new Alembic revision (the next free revision on `development` at build time; AIAD-201 and AIAD-377 also add migrations; one head only); drop and create `curated.v_client_360_teamos` with the three columns (keep the GRANT; the downgrade restores the AIAD-397 view).
- API and UI: add `overview`, `successCriteria` and `businessValue` to each project in `client360.py` and `docs/api/openapi.yaml`. In `frontend/src/features/client360/`, show them under the headings "Overview", "Success criteria" and "Business value". Render the text as plain text (no HTML); keep the line breaks.
- Personal data: the sections are free text and can name people. Add the new columns to the §9 row "TeamOS page text" in `docs/architecture.md` and to `backend/tests/compliance/pii_columns.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`, `### REQ-057`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). Public repository: no real client, person, ID or URL.
- Never log page text.
- At most one extra Notion call sequence per changed project page (the block list); the request budget share (REQ-011) stays.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400, stop and tell the Orchestrator.
- Do not change a Tech Lead merge path. The `docs/architecture.md` §9 change is part of this PR.
- Design: follow the design system (`design:` in `project/project.yaml`); semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076); a status shows as text, never by colour only.

## Out of scope
- The Team table (AIAD-399). Any change to the knowledge index.

## Done when
- [ ] Client 360 with the TeamOS card is in the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through the new sections passes (REQ-076).
- [ ] Given a project page with a "Project Overview" heading and 600 characters of text, when the sync runs, then `core.project.overview` holds at most 300 characters of that text (REQ-005).
- [ ] Given "Success Criteria" with three list items and "Business Value / Why This Project Exists" with one paragraph, then both are stored, each at most 500 characters, and the list items are lines that start with "- " (REQ-005).
- [ ] Given a page without these sections, then the fields are null and Client 360 shows nothing for them (REQ-030).
- [ ] Given an excluded page, then nothing of it is fetched or stored (REQ-057).
- [ ] Given Client 360, then each project shows the three sections as plain text; text such as `<script>` shows as text (REQ-030).
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-398 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
