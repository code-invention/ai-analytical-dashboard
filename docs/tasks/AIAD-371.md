# AIAD-371: List the Notion databases of the TeamOS access and resolve a pasted Notion link

**Story:** AIAD-356 · **Requirement IDs:** REQ-091, REQ-005, REQ-067, REQ-057 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 320)
**Risk:** risk:medium — New Admin read endpoints that call Notion with the stored access. No write, no migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-349, AIAD-368
**Branch:** `feat/AIAD-371-teamos-database-list` off `development` · **Approx. changed lines:** 340
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin chooses the TeamOS projects database from a list of the databases that the stored access can read, or by a pasted Notion link, and never types an ID.

## Context
- Model: `GET /api/admin/connectors/jira/projects` in `backend/src/aiad/admin/connectors.py` (stored access through `_connector_setup`, 503 on `RateLimitedError`, 502 on other errors, only the class name in the log).
- Add `GET /api/admin/connectors/teamos/databases` → `{databases: [{id, title, parentTitle}], truncated}` sorted by title. Use the Notion search with the database filter and the same `Notion-Version` header as `backend/src/aiad/connectors/teamos/connector.py`. Stop after 500 databases (`truncated: true`). `parentTitle`: read the title of each different parent page once per request, at most 50 reads; after that leave it out.
- Add `POST /api/admin/connectors/teamos/resolve-link` `{url}` → `{id, title}`. Take the 32-hex ID from the link text only (hosts `notion.so`, `www.notion.so` and `*.notion.site`; with or without dashes; ignore `?v=` and `#`). Never fetch the pasted URL (SSRF). Then read the database with the stored access. Failure classes (422 with the message from `backend/src/aiad/admin/access_messages.py`): `not_notion_link`, `not_a_database` (the ID is a page, for example "This link opens a page, not a database. Open the projects database in Notion and copy its link."), `not_readable`.
- Excluded pages (REQ-057, for example HR pages): both endpoints reuse the ancestor check of the connector (`_is_excluded` and `_parent_excluded` in `backend/src/aiad/connectors/teamos/connector.py`, with the excluded list from `app.excluded_page` through the same loader). Do not copy the check; call it or move it to a shared helper. It fails closed. Skip a database when the database or one of its ancestors is on the excluded list, or when an ancestor cannot be read. Run the check before you use any title: never return or log the title, parent title or ID of a skipped database, and never read the parent title of an excluded page. The log holds a count of skipped databases only. The ancestor reads count toward the 50-read limit; reuse the verdict cache of the check.
- In `resolve-link`, a database under an excluded page gives 422 `excluded_page` without its title (message for example "This database is under a page on the excluded list. Choose another database or change the excluded pages.").
- The titles are read live and are not stored (docs/architecture.md §9).
- The selection is saved with the existing `PUT /api/admin/connectors/teamos` (`projectsDatabaseId`), which AIAD-349 validates. Update `docs/api/openapi.yaml`.
- Design: docs/architecture.md §5.2 "Data sources page" ("Choose what to sync").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-091`, `### REQ-005`, `### REQ-067`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic Notion IDs only in tests (for example `0123456789abcdef0123456789abcdef`).
- The response holds titles and IDs only, never page content (REQ-053), and nothing of a database under an excluded page (REQ-057).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The dialog step 3 UI.
- A Notion workspace search for pages.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given three databases, then the list is sorted by title with the parent titles (REQ-091).
- [ ] Given no database, then the list is empty and `truncated` is false (REQ-091).
- [ ] Given a database view link with `?v=`, then resolve returns the database ID and title; given a page link, then 422 `not_a_database`; given another host or plain text, then 422 `not_notion_link`; given an unreadable database, then 422 `not_readable` (REQ-091).
- [ ] Given a database whose parent page is on the excluded list, and a database under a grandchild of an excluded page, then the list holds neither of them, the fake transport saw no title read of the excluded page, and the response and the captured log hold no title or ID of them (REQ-057).
- [ ] Given a database with an ancestor that cannot be read, then the list skips it (fail closed) (REQ-057).
- [ ] Given a link to a database under an excluded page, then resolve returns 422 `excluded_page` and the body holds no title (REQ-057).
- [ ] Given any resolve call, then the fake transport saw requests to the Notion API host only (SSRF check).
- [ ] Given a non-Admin, then 403; given a rate limit, then 503 (REQ-091).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-091")`, or `REQ-091` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_teamos_databases.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-371 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
