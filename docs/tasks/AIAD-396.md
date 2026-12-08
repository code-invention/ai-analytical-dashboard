# AIAD-396: Show every TeamOS project of a client on Client 360, with a clear empty state

**Story:** AIAD-42 · **Requirement IDs:** REQ-030, REQ-005, REQ-077 · **Labels:** backend, frontend · **Estimate:** M · **Sprint:** 2 (rank 321.5, right after AIAD-372)
**Risk:** risk:high — It adds an Alembic migration (it replaces a curated view). No data moves. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-396-client360-teamos-projects` off `development` · **Approx. changed lines:** 220 (tests included)
**Planned:** 2026-12-08 (planner), Client 360 gap that the Tech Lead raised on 2026-12-08.

## Goal
Client 360 lists every TeamOS project whose Client property names the client: name, status, last-edited date and a link to the project page in TeamOS. When a client has two projects, both show. When it has none, the card says so.

## Context
- Domain rule (Tech Lead, 2026-12-08): a project is a client engagement. The TeamOS "Projects" database has one row per project. Its "Client" property names the client. One client can have two or more projects. Each row opens a project page in Notion.
- Bug (from the code): the card "TeamOS client page" is empty for a linked client and shows no text.
  - `curated.v_client_360_teamos` (`backend/migrations/versions/0032_v_client_360.py`, view `v_client_360_teamos`, line 96) joins `core.document` on `d.client_id = tc.id`.
  - TeamOS clients come from the Client property of the project rows (AIAD-316, `source_id` `name:<hash>`). A project-page document gets only `project_id`; its `client_id` stays NULL (`backend/src/aiad/connectors/teamos/core_mapping.py`, about lines 155-170). So no page reaches the client.
  - The TeamOS `core.project` rows (`source = 'notion'`) already have `client_id` = the TeamOS client, `name` and `status`.
- Fix in the view, not in the mapping: add a migration `backend/migrations/versions/<rev>_v_client_360_teamos_projects.py` with the next free revision on `development` at build time (`down_revision` = the current head; one head only). AIAD-201 (sprint 2, rank 316) and AIAD-377 (sprint 2, rank 329) also add migrations and have no dependency link to this task, so run `alembic heads` after you merge `origin/development`. Under `SET LOCAL ROLE aiad_curated_owner`, drop and create `curated.v_client_360_teamos` with the columns `tenant_id, client_id, project_id, project_name, status, url, last_edited_at`:
  AIAD client `c` (`source = 'aiad'`, active) → `core.source_ref` (`entity_type = 'client'`, `source = 'notion'`) → TeamOS client `tc` → `core.project tp` (`tp.source = 'notion'`, `tp.client_id = tc.id`) → `LEFT JOIN core.document d ON d.project_id = tp.id` (URL and last-edited date of the project page). Repeat the `GRANT SELECT ... TO aiad_app, aiad_ai` of 0032. The downgrade restores the 0032 definition.
- API (`backend/src/aiad/dashboards/client360.py`): `_PAGES` → `_PROJECTS`, `ORDER BY last_edited_at DESC NULLS LAST, project_name`, limit 20. Response `teamos: {status: "ok", projects: [{projectId, name, status, url, lastEditedAt}]}` (replaces `pages`). Update the `Client360` schema in `docs/api/openapi.yaml`.
- UI (`frontend/src/features/client360/`): `api.ts` type, `Client360View.tsx` (TeamOS `SectionCard`, about line 143), `strings.ts`. Title `teamosTitle: 'TeamOS projects'`. One list item per project: the name as a link (use the existing `safeHref`; no link if it returns null), the status as text, the "edited" date. Empty list: the text "No TeamOS project names this client yet. A project shows here when the Client property of its row in the TeamOS projects database names this client." The unlinked case keeps "No linked record".
- PII test: `backend/tests/compliance/pii_columns.yaml` lists `curated.v_client_360_teamos.title`. Replace it with the new column names. Map `project_name` to the row in `docs/architecture.md` §9 that covers project names; if no row fits, put it under `reviewed_not_personal` with a one-line reason.
- Tests: `backend/tests/api/test_client360.py` and `frontend/src/features/client360/client360.test.tsx`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-030`, `### REQ-005`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). The repository is public: no real client name, person, ID or URL. Use names like "Example Client A" with the projects "Portal" and "Mobile App" and URLs on `https://www.notion.so/example-...`.
- No change to the TeamOS sync or mapping.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (list in the `code-host` skill).

## Out of scope
- Project link properties and start date (AIAD-397). Page sections (AIAD-398). Team table (AIAD-399).
- The page of an optional TeamOS clients database (`clientsDatabaseId`). The view now shows project pages only.

- Design: follow the design system (`design:` in `project/project.yaml`); semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076); a status shows as text, never by colour only.

## Done when
- [ ] Client 360 with the TeamOS card is in the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations; a keyboard-only walk through the new links passes (REQ-076).
- [ ] Given an AIAD client linked to a TeamOS client that two project rows name, when Client 360 opens, then the TeamOS card lists both projects with name, status, last-edited date and a link to each project page (REQ-030).
- [ ] Given a project row without a stored page document, then the project shows with its name and status and without a link (REQ-030).
- [ ] Given a linked TeamOS client that no project row names, then the card shows the empty-state text above (REQ-030).
- [ ] Given a project of another client or another tenant, then it does not show (REQ-030).
- [ ] Given `alembic downgrade -1` after `upgrade`, then the 0032 view is back.
- [ ] Given `alembic heads`, then there is one head.
- [ ] Tests carry their requirement ID (`@pytest.mark.req("REQ-030")`, or `REQ-030` in the Vitest title). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-396 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
