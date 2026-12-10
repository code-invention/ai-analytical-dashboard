---
key: AIAD-425
type: task
title: "TeamOS page sections: read the nested lines of list items, prove that a
  reconcile keeps the sections, and show the list indent"
status: done
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 2922
pr: "373"
---
## Goal
The overview, success criteria and business value of a TeamOS project (AIAD-398) show the nested lines of a list item, as the page shows them. A database-level test proves that a reconcile run keeps the stored sections. The UI shows the two-space indent of a list continuation line.

Today:
- `page_sections` in `backend/src/aiad/connectors/teamos/mapping.py` (about lines 164-200) reads only the top-level blocks. The docstring says "children are ignored". A list item with nested items (`has_children: true`) loses its nested lines, so a section can miss most of its text.
- `reconcile()` makes no block read (PR #311 decision). Unit tests prove that reconcile reads no blocks (`backend/tests/connectors/teamos/test_project_sections.py`, about lines 196-211). No test with the real database proves that a reconcile run leaves `core.project.overview`, `success_criteria` and `business_value` (and `curated.v_client_360_teamos`) unchanged.
- `frontend/src/features/client360/ExpandableText.tsx` (about line 37) uses `whitespace-pre-line`, which collapses the two-space indent that `clean_section` keeps.
- The sync-level test for "cut at a word boundary" (`test_project_sections.py`, about line 92) checks only the length and the "…".

Requirements: REQ-005, REQ-030, REQ-077, REQ-011, REQ-057, REQ-076 · Risk: risk:high (it stores more page text that can name people, REQ-077) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: main-session findings on PR #311 (no database-level reconcile test; nested children of list items are not read); PR #311 review, round 2 findings 2 and 4, and round 3 finding 2.

Planning (2026-12-09): brief `docs/tasks/AIAD-425.md` · ≈330 lines · ≈1.3M tokens. If the PR passes 400 lines, split the frontend part (`ExpandableText.tsx` and the screenshots) into its own task. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`: for a list item with `has_children`, read one level of children inside a section. Count each call against the per-page block budget (`MAX_LIVE_BLOCK_PAGES`, REQ-011). Apply the same 403/404 and 401/5xx rules as for the page blocks. Never read children of an excluded page (REQ-057).
- `backend/src/aiad/connectors/teamos/mapping.py`: write a nested line with a two-space indent and "- ".
- `backend/tests/connectors/teamos/test_project_sections.py`: nested list items; the call budget; the word-boundary assert `fields["overview"].removesuffix("…").endswith(...)`.
- `backend/tests/connectors/teamos/test_reconcile_sections.py` (new, marker `integration`): backfill a project with sections, run a reconcile, and assert that the three columns and the view row are unchanged.
- `frontend/src/features/client360/ExpandableText.tsx`: `whitespace-pre-wrap`; `frontend/src/features/client360/client360.test.tsx`; `frontend/e2e/screens/aiad-398.spec.ts` and `docs/design/screens/aiad-398/` (screenshots with a nested line).

## Acceptance checks
- Given a list item with two nested items, when the sync reads the page, then the section holds three lines and the nested lines start with two spaces (REQ-005, REQ-030).
- Given a page whose nested read answers 403, then the section keeps the top-level lines and one warning holds the page ID only (REQ-077).
- Given stored sections, when a reconcile runs against PostgreSQL, then the three columns are unchanged (REQ-057).
- Given a section with an indented line, then the Client 360 page shows the indent (REQ-030, REQ-076).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos` with `AIAD_TEST_DATABASE_URL` set, and `cd frontend && npm test -- src/features/client360`

## Dependencies
- AIAD-399 (PR #312 changes `connector.py` and `mapping.py`)
- AIAD-424 (it changes `_read_blocks`)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): Artifact read of design.url and design.design_system_url not completed (the tool serves no content for these type-based links: https://claude.ai/artifact/K34L6AoAmeGeGj2UJEPXwc and https://claude.ai/artifact/7kAm8MGCYCuF18kU8MLb2U). Used board 08 A and docs/design/client360-projects.md. The style change is one class: whitespace-pre-wrap in place of whitespace-pre-line; no new style.
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (backend-engineer): PR #373
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): (1) One PR of about 437 changed lines, above the 400-line target. The split rule of the brief is not applied, because the lines belong to one change. (2) The read of the design Artifact failed. The build used the board PNG files and the existing components, with no new style. PR #373, Bot review APPROVE on 032fdd69.
