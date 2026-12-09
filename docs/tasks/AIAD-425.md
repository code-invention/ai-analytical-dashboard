# AIAD-425: TeamOS page sections: read the nested lines of list items, prove that a reconcile keeps the sections, and show the list indent

**Story:** AIAD-42 · **Requirement IDs:** REQ-005, REQ-030, REQ-077, REQ-011, REQ-057, REQ-076 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 3 (rank 2922)
**Risk:** risk:high — the sync stores more page text, and page text can name people (REQ-077); it also adds Notion calls inside the per-page budget (REQ-011). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-424 (it changes `_read_blocks` and `safe_text.py`)
**Branch:** `feat/AIAD-425-teamos-nested-lines` off `development` · **Approx. changed lines:** 330 (tests included, screenshots not counted) · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Item: `docs/backlog/items/AIAD-425.md`.

## Goal
The overview, success criteria and business value of a TeamOS project (AIAD-398) hold the nested lines of a list item, with a two-space indent, as the page shows them. A database test proves that a reconcile run leaves the stored sections unchanged. Client 360 shows the indent.

## Context
- Why: `page_sections` in `backend/src/aiad/connectors/teamos/mapping.py` (about lines 187-215) reads only the top-level blocks; its docstring says "nested children are ignored". A list item with `has_children: true` loses its nested lines. `reconcile()` makes no block read (PR #311 decision), and only unit tests prove it (`backend/tests/connectors/teamos/test_project_sections.py`, about lines 196-211). `frontend/src/features/client360/ExpandableText.tsx` line 37 uses `whitespace-pre-line`, which collapses the two-space indent that `clean_section` keeps.
- Files to change or add:
  - `backend/src/aiad/connectors/teamos/connector.py`: in `_records` (about line 367), after the page blocks are read, read one level of children for each list item (`_LIST_ITEMS` of `mapping.py`) with `has_children: true` that is inside a known section. Use `_read_blocks(child_id, lenient=True, max_blocks=...)` from AIAD-424. Count every call against the block budget of the page (`MAX_LIVE_BLOCK_PAGES`, line 39): stop reading children when the page has used its budget, and keep the lines read so far. Apply the rules of `_read_blocks`: 403 or 404 gives no children and one warning with the page ID only; 401 and 5xx raise. Never read children of an excluded page (REQ-057: `_is_excluded` runs before any block read). Pass the children to `page_sections`, for example as a map from the parent block ID to its child blocks.
  - `backend/src/aiad/connectors/teamos/mapping.py`: `page_sections` writes a nested list item as a line that starts with two spaces and "- ", and a nested paragraph with two spaces. Update the docstring. `clean_section` (in `backend/src/aiad/safe_text.py`) keeps the two-space indent already; do not change it.
  - `backend/tests/connectors/teamos/test_project_sections.py`: nested list items; a nested read that answers 403; the call budget; the word-boundary assert at about line 92 becomes `fields["overview"].removesuffix("…").endswith(<a whole word>)`.
  - `backend/tests/connectors/teamos/test_reconcile_sections.py` (new, marker `integration`): backfill a synthetic project with three sections into PostgreSQL, run a reconcile, and assert that `core.project.overview`, `success_criteria`, `business_value` and the row of `curated.v_client_360_teamos` are unchanged. Use the fixtures of `backend/tests/sync/conftest.py` and the fake Notion client of the TeamOS tests.
  - `frontend/src/features/client360/ExpandableText.tsx` line 37: `whitespace-pre-wrap` in place of `whitespace-pre-line`; a test in `frontend/src/features/client360/client360.test.tsx` that an indented line keeps its two spaces.
  - `frontend/e2e/screens/aiad-398.spec.ts`: add a nested list item to the mocked project and save the screenshots again into `docs/design/screens/aiad-398/` (or the folder that the spec writes to).
- File overlap: AIAD-424 (dependency) changes `connector.py` and `safe_text.py`; AIAD-419 changes `client360.test.tsx`. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-008. Design spec: `docs/design/client360-projects.md`. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`, `### REQ-011`, `### REQ-057`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Board: `docs/design/boards/08-dashboard-templates-a-e.png` (template A) and `docs/design/client360-projects.md`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). Minimum width 1280 px; 200% zoom is 640 x 400 CSS px at device scale factor 2 (ADR-015): the pre-wrap text must reflow, with no horizontal scroll. axe in Chromium (AIAD-416).
- Read only one level of children. The 2000-character limit of a section stays.
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: invented names only; no real tenant, client or person name, no real ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If the diff passes 400 lines, stop and ask the Orchestrator to split the frontend part (`ExpandableText.tsx` and the screenshots) into its own task.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The Team table (AIAD-399, AIAD-424, AIAD-427).
- Children deeper than one level; toggles, columns and synced blocks.
- A backfill on Dev (AIAD-432, external).

## Done when
- [ ] Given a list item with two nested items, when the sync reads the page, then the section holds three lines and the nested lines start with two spaces and "- " (REQ-005, REQ-030).
- [ ] Given a page whose nested read answers 403, then the section keeps the top-level lines and one warning holds the page ID only (REQ-077).
- [ ] Given a page with many nested items, then the block reads of the page stay within `MAX_LIVE_BLOCK_PAGES` calls (REQ-011).
- [ ] Given an excluded page, then no block or child read happens (REQ-057).
- [ ] Given stored sections, when a reconcile runs against PostgreSQL, then the three columns and the view row are unchanged (REQ-057).
- [ ] Given a section with an indented line, then Client 360 shows the indent (REQ-030, REQ-076); screenshots at 1280 px and at 200% in the PR body, next to board 08 A. No waiver.
- [ ] Tests carry their requirement ID (`@pytest.mark.req(...)`, `[REQ-030]` in Vitest titles); coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos` with `AIAD_TEST_DATABASE_URL` set, and `cd frontend && npm test -- src/features/client360`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-425 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
