# AIAD-399: Show the team table (all rows, no contact email) per TeamOS project on Client 360

**Story:** AIAD-42 · **Requirement IDs:** REQ-005, REQ-030, REQ-076, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2 (rank 2905.84, right after AIAD-398; Tech Lead 2026-12-08, main session, moved from sprint 3)
**Risk:** risk:high — It stores personal data (names of Code Invention staff and client staff) and adds an Alembic migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-398
**Branch:** `feat/AIAD-399-teamos-team-table` off `development` · **Approx. changed lines:** 350 (tests and screenshot spec included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), split from AIAD-398 on 2026-12-08. Moved to sprint 2 on 2026-12-08 (Tech Lead 2026-12-08, main session: Client 360 shows the full TeamOS project details now).

## Goal
The TeamOS sync stores every row of the "Team" table of each project page: role, name and responsibilities. Client 360 shows the table in each project card. AIAD does not store or show the contact email.

## Context
- Tech Lead decisions 2026-12-08 (via main session): keep all rows, client staff included; AIAD does not store or show the contact email.
- **Layout (Tech Lead 2026-12-08, main session):** after AIAD-408, Client 360 shows a full-width "Projects" section below the hours chart, one card per project (`frontend/src/features/client360/ProjectsSection.tsx`). The TeamOS card in the 1/3 column is a summary only; do not add project details to it. Spec and reference for the reviewer: `docs/design/client360-projects.md` (row "Team table"). Board: 08 A ("Recent transactions" table).
- AIAD-397, AIAD-398 and AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/`, so they run one at a time: 408 → 397 → 398 → 399. Merge `origin/development` before review.
- After AIAD-398, the TeamOS sync reads the block children of a changed project page with one small block-reader function, and `curated.v_client_360_teamos` has the overview, success criteria and business value columns.
- The section "Team" holds a Notion `table` block with the columns Role, Name, Responsibilities and Contact email. A `table` block has no `rich_text`; its `table_row` children need one more call: `GET /v1/blocks/{table_id}/children` (paginated). That is why the knowledge index does not hold the table and why AIAD reads the blocks in the sync.
- Sync (`backend/src/aiad/connectors/teamos/connector.py`): find the first `table` block after the heading "Team" (case-insensitive). Read its rows. With `has_column_header`, the first row maps the columns by name (Role, Name, Responsibilities; case-insensitive); without a header row, store nothing. Drop every other column, the contact email included, in the connector, before the record goes to `raw`. Keep all rows; as a safety limit, stop at 100 rows. Each cell is at most 200 characters. No heading or no table: null.
- Mapping and store: add `team` (list of `{role, name, responsibilities}`) to `PROJECT_FIELDS` and `map_project` (`mapping.py`); the module docstring says that team names now enter and emails never do. New column `core.project.team jsonb NULL`; new Alembic revision (the next free revision on `development` at build time; AIAD-377 and AIAD-404 also add migrations in sprint 2; one head only; check that `alembic heads` gives one head); drop and create `curated.v_client_360_teamos` with `team` (keep the GRANT; the downgrade restores the AIAD-398 view).
- API and UI: add `team` to each project in `client360.py` and `docs/api/openapi.yaml`. In `frontend/src/features/client360/`, show in each project card, after the text sections of AIAD-398, a design-system table (mono uppercase headers on `bg-subtle`, as the 08 A "Recent transactions" table) with the caption "Team of <project>" and the headers Role, Name, Responsibilities (plain text, `<th scope="col">`). No table when `team` is null.
- Personal data: amend the existing §9 row "TeamOS project team (Notion user IDs, roles)" in `docs/architecture.md` (do not add a second row): "TeamOS project team (Notion user IDs, roles; Team table: names, roles and responsibilities of Code Invention staff and client staff; never the contact email)", stored in `raw.record` and `core.project` (`team`), shown through `curated.v_client_360_teamos`; access as Client 360; kept while the page is shared and not excluded. Add the matching entries to `backend/tests/compliance/pii_columns.yaml`.
- Never-store scan (REQ-077): extend the synthetic fixture with a team table that has a contact email (on `example.com`), and prove that the scan finds it nowhere in `raw`, `core`, the index or the logs.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`, `### REQ-057`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). Public repository: names like "Alex Example", emails only on `example.com`.
- Never log page text, names or emails.
- At most one extra Notion call sequence per changed project page (the table rows); the request budget share (REQ-011) stays.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400, stop and tell the Orchestrator.
- Do not change a Tech Lead merge path. The `docs/architecture.md` §9 row is part of this PR.
- Design: follow the design system (`design:` in `project/project.yaml`); semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076); a status shows as text, never by colour only.

## Out of scope
- The contact email column (Tech Lead 2026-12-08: not stored, not shown). A filter by company of the person (all rows stay). Any change to the knowledge index. The Projects section layout and the TeamOS summary card (AIAD-408).

## Done when
- [ ] Client 360 with the Projects section is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through the team table passes (REQ-076).
- [ ] Given a "Team" table with Role, Name, Responsibilities and Contact email and rows for Code Invention staff and client staff, when the sync runs, then AIAD stores role, name and responsibilities of every row (REQ-005).
- [ ] Given the same table, then the never-store scan finds the synthetic contact email nowhere in `raw`, `core`, the index or the logs (REQ-077).
- [ ] Given a table with 101 rows and a cell of 250 characters, then AIAD stores the first 100 rows and cuts the cell to 200 characters (REQ-005).
- [ ] Given a table without a header row, or a page without a "Team" heading, then `team` is null and Client 360 shows no table (REQ-030).
- [ ] Given an excluded page, then nothing of it is fetched or stored (REQ-057).
- [ ] Given Client 360, then each project card in the Projects section shows a three-column team table with a caption after the text sections, and no email (REQ-030).
- [ ] Screenshots: `frontend/e2e/screens/aiad-399.spec.ts` (reuse the synthetic Client 360 mock of `aiad-408.spec.ts`; add a team table of 4 rows with names like "Alex Example") saves full-page PNGs of Client 360 at 1280×800 and 1536×900 (Chromium). Commit copies in `docs/design/screens/aiad-399/`. The PR body shows each PNG next to board 08 A with the element table of `docs/design/client360-projects.md`: "matches" or "differs: <reason>". No waiver.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-399.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-399 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
