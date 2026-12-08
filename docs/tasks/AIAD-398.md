# AIAD-398: Show the project overview and the team table per TeamOS project on Client 360

**Story:** AIAD-42 · **Requirement IDs:** REQ-005, REQ-030, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 3 (rank 4060)
**Risk:** risk:high — It stores personal data (names of team members) and adds an Alembic migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-397
**Branch:** `feat/AIAD-398-teamos-overview-team` off `development` · **Approx. changed lines:** 380 (tests included)
**Planned:** 2026-12-08 (planner), Client 360 gap that the Tech Lead raised on 2026-12-08.

## Goal
The TeamOS sync stores a short "Project Overview" and the "Team" table (role, name, responsibilities) of each project page. Client 360 shows them per project. AIAD does not store or show the contact email.

## Context
- After AIAD-397, `curated.v_client_360_teamos` has one row per TeamOS project with links and start date, and the API returns `teamos.projects[]`.
- A project page body has the sections "Project Overview", "Success Criteria", "Business Value / Why This Project Exists" and "Team". "Team" holds a Notion `table` block with the columns Role, Name, Responsibilities, Contact email.
- **Source decision: read the synced page blocks during the TeamOS sync, not the knowledge index.**
  - The index (AIAD-145/276, `backend/src/aiad/knowledge/index_job.py`) holds plain-text chunks. The block-to-text code (`connector.py`, `_block_text`) reads `rich_text` only. A `table` block has no `rich_text`, and its `table_row` children need one more call (`GET /v1/blocks/{table_id}/children`). So, from the code, the Team table is not in the index.
  - Chunks split by size, not by heading, so the overview section cannot be cut out reliably.
  - The index is for search (REQ-021). Client 360 needs small, structured and repeatable fields.
- Sync (`backend/src/aiad/connectors/teamos/connector.py`): for a project page that is not excluded and whose `last_edited_time` changed, read the block children (same pagination limit as `MAX_LIVE_BLOCK_PAGES`). Overview: the paragraph text after a `heading_1|2|3` whose text is "Project Overview" (case-insensitive), up to the next heading, cut to 300 characters at a word boundary with "…". Team: the first `table` block after the heading "Team"; read its rows; the header row maps the columns by name (Role, Name, Responsibilities; case-insensitive). Drop every other column, the contact email included, before the record leaves the connector. At most 20 rows; each cell at most 200 characters. No heading or no table: null.
- Mapping and store: add `overview` and `team` (list of `{role, name, responsibilities}`) to `PROJECT_FIELDS` and `map_project` (`mapping.py`); update the module docstring (names of team members now enter; emails and other page text still never do). New columns `core.project.overview text NULL` and `core.project.team jsonb NULL`; new Alembic revision (next free number, expected 0040); drop and create `curated.v_client_360_teamos` with the two columns (keep the GRANT).
- API and UI: add `overview` and `team` to each project in `client360.py` and `docs/api/openapi.yaml`. In `frontend/src/features/client360/`, show the overview as one paragraph and the team as a table with a caption ("Team of <project>") and the headers Role, Name, Responsibilities.
- Personal data: team names are personal data of employees (and maybe of client staff). Add a row to the PII inventory in `docs/architecture.md` §9 (`core.project.team`, `raw.record`, the view column; access as Client 360; kept while the page is shared and not excluded) and the matching entries in `backend/tests/compliance/pii_columns.yaml`. Extend the never-store scan fixture with a synthetic contact email in the team table and prove it is not stored.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-005`, `### REQ-030`, `### REQ-077`, `### REQ-057`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). Public repository: names like "Alex Example", emails only on `example.com`.
- Never log page text, names or emails.
- At most two extra Notion calls per changed project page; the request budget share (REQ-011) stays.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400, stop and tell the Orchestrator (split: overview first, team table second).
- Do not change a Tech Lead merge path. The `docs/architecture.md` §9 row is part of this PR.
- If the Tech Lead decides before you start that the contact email shows, stop and ask the Orchestrator for an updated brief.

## Out of scope
- "Success Criteria" and "Business Value" sections. The contact email column. Any change to the knowledge index.

## Done when
- [ ] Given a project page with a "Project Overview" heading and 600 characters of text, when the sync runs, then `core.project.overview` holds at most 300 characters of that text (REQ-005).
- [ ] Given a "Team" table with Role, Name, Responsibilities and Contact email, then AIAD stores role, name and responsibilities per row, and the never-store scan finds the synthetic email nowhere in `raw`, `core`, the index or the logs (REQ-005, REQ-077).
- [ ] Given a page without these sections, then both fields are null and Client 360 shows nothing for them (REQ-030).
- [ ] Given an excluded page, then nothing of it is fetched or stored (REQ-057).
- [ ] Given Client 360, then each project shows the overview and a three-column team table (REQ-030).
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-398 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
