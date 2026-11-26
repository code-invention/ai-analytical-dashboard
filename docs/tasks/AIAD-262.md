# AIAD-262: Drop app.excluded_page.title and tighten the excluded-pages request schema

**Story:** AIAD-69 · **Requirement IDs:** REQ-077, REQ-057 · **Labels:** backend · **Estimate:** S · **Sprint:** 1 (delivery lead decision, delegated by the Tech Lead, 2026-11-25)
**Risk:** risk:high — personal data (HR content) and a data migration. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-135 (creates `app.excluded_page`, the API and the import command; PR #100)
**Branch:** `fix/AIAD-262-drop-excluded-page-title` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
AIAD stores no title for an excluded TeamOS page. The table `app.excluded_page` has no `title` column. The Admin API, the import command `aiad excluded-pages import` and `docs/api/openapi.yaml` accept and return the page ID only. The POST request body refuses unknown fields, and the OpenAPI spec says so.

## Context
- **Why** (source: PR #100 re-review, finding 1 (PII) and finding 3 (OpenAPI nit)):
  - REQ-077 (`docs/requirements.md`, `### REQ-077`): AIAD never stores excluded TeamOS pages, HR pages included.
  - An HR page title (for example a review with the name of a person) is HR content. AIAD-135 stores it in `app.excluded_page.title`.
  - The page ID is enough to manage the list. An Admin opens the page in Notion to see what it is.
- **Current state on `development`** (after AIAD-135, commit `a2e97eb`):
  - `backend/migrations/versions/0013_excluded_page.py` creates the table with `title text CHECK (title <> '' AND length(title) <= 300)` (nullable, inline unnamed CHECK; PostgreSQL names it `excluded_page_title_check`).
  - `backend/src/aiad/admin/excluded_pages.py`:
    - `MAX_TITLE = 300`.
    - `_LIST` selects `page_id, title, added_at`; `_INSERT` inserts `tenant_id, page_id, title`.
    - `ExcludePageBody` has `model_config = ConfigDict(extra="forbid")`, `pageId` and `title`. After `title` is removed, a body with `title` gets 422 from the `extra="forbid"` rule. Keep `extra="forbid"`.
    - `add_pages(session, tenant_id, pages: Iterable[tuple[str, str | None]])` inserts `(page_id, title)` pairs and queues one reconcile job.
    - `parse_import(lines)` reads `<pageId> [title]` per line and returns `(page_id, title | None)` pairs. Blank lines and `#` comment lines are skipped.
    - `list_excluded_pages` returns `{"pageId", "title", "addedAt"}`; `exclude_page` passes `body.title`.
  - `backend/src/aiad/cli.py`: `_read_import(file)` and `_excluded_pages_import(tenant, pages)` use `list[tuple[str, str | None]]`. The `import` sub-command help says "one `<pageId> [title]` per line".
  - `docs/api/openapi.yaml`, path `/api/admin/teamos/excluded-pages`: the GET item schema has `title: { type: [string, "null"] }`; the POST request body schema has `title: { type: string, minLength: 1, maxLength: 300 }` and no `additionalProperties`.
  - `backend/tests/admin/test_excluded_pages.py`: tests that use titles include the `parse_import` test with `"Synthetic salary review"`, `test_req057_import_rejects_a_title_over_the_api_limit`, and `test_req057_added_page_is_listed_and_queues_one_reconcile_job` (posts and lists a title).
  - `docs/tasks/AIAD-222.md` (runbook brief) says the import format is `<pageId> [title]`.
- **Migration numbering:** 0014 is AIAD-140 (PR #102) and 0015 is AIAD-244 (PR #103). Both are not merged yet. This task and AIAD-142 take 0016 and 0017 in merge order. Only one of the two is built at a time.
- Tests: `backend/tests/db/conftest.py` has `alembic_config(url)` and the fixtures `owner_url` and `migrated_url`. `backend/tests/db/test_roles.py::test_req066_migration_downgrades_and_upgrades_again` downgrades to `base` and upgrades to `head`.
- Read first: `CLAUDE.md`, `project/project.yaml`. Standards: the `engineering-standards` skill.

## Changes
### Step 1: migration
- Add `backend/migrations/versions/0016_drop_excluded_page_title.py`. The number is a placeholder: at merge-in, set `down_revision` to the current head on `development` and use the next free number. `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- `upgrade()`: `ALTER TABLE app.excluded_page DROP COLUMN title`. The CHECK goes with the column.
- `downgrade()`: add the column again, nullable, with the same CHECK as 0013: `ALTER TABLE app.excluded_page ADD COLUMN title text CHECK (title <> '' AND length(title) <= 300)`. Check 0013 again before you write it. Old titles do not come back (the data is gone); say this in the docstring.
- Keep the SQL inline, as 0013 does (a later code change must not change what the migration does).
- Grants and RLS policies are on the table, not on the column. Do not change them.

### Step 2: API
In `backend/src/aiad/admin/excluded_pages.py`:
- Remove `MAX_TITLE` and `title` from `ExcludePageBody`, `_LIST`, `_INSERT` and the GET response. The GET items are `{"pageId", "addedAt"}`.
- `add_pages` takes page IDs only: `pages: Iterable[str]`. Update the module docstring if it mentions titles.

### Step 3: import command
- `parse_import` returns `list[str]` (normalised page IDs). The file format is one page ID per line. Blank lines and `#` comment lines stay skipped.
- **Decision: text after the page ID is rejected, not ignored.** A line such as `<pageId> Salary review` raises `ValueError("line <n>: only one page ID per line")` (or similar). Reason: the import never reads title text in, and an operator who uses the old format sees the change at once. The whole import fails and writes nothing, as for a bad page ID today.
- The error message never contains the line text. It names the line number only.
- In `backend/src/aiad/cli.py`, update the types and the help text to "one `<pageId>` per line".

### Step 4: OpenAPI
In `docs/api/openapi.yaml`, path `/api/admin/teamos/excluded-pages`:
- Remove `title` from the GET item schema and from the POST request body schema.
- Add `additionalProperties: false` to the POST request body schema. Make no other change to the path.

### Step 5: tests
In `backend/tests/admin/test_excluded_pages.py` (tag each new or changed test with `@pytest.mark.req("REQ-057")` or `@pytest.mark.req("REQ-077")`):
- `POST` with `{"pageId": ..., "title": "Synthetic HR page"}` gets 422 and adds no row (REQ-077).
- `GET` items have exactly the keys `pageId` and `addedAt` (REQ-077).
- `parse_import`: a line with text after the page ID is rejected with its line number; the error text does not contain that text. Blank lines, `#` comments and IDs with dashes still work. Remove the title-length test.
- The import command with a file that has a line `<pageId> Synthetic salary review` exits 1 and writes no row.
- Migration: after `upgrade head`, `information_schema.columns` has no `title` for `app.excluded_page` (REQ-077). A downgrade test: downgrade one step from this revision, the column exists again and its CHECK rejects `''`; then upgrade to `head` again. Put it next to the other migration tests in `backend/tests/db/` and use `alembic_config`.
- Update the existing tests that post, list or import titles.

### Step 6: runbook brief
- In `docs/tasks/AIAD-222.md`, change the import format `<pageId> [title]` to `<pageId>` only, and add: "a line with text after the page ID is rejected (exit 1)". Do not change the rest of that brief.

## Constraints
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). Titles in tests are synthetic.
- Error messages and logs never echo a line of the import file or a request body value.
- No new dependency. No change to the RLS policies or grants of `app.excluded_page`.
- One PR into `development`, Conventional Commits (`fix(admin): ...`), under 250 changed lines. Agents never push: commit on the branch and tell the Orchestrator; the Tech Lead pushes, then the Orchestrator opens the PR.

## Out of scope
- The excluded-pages screen (AIAD-203). It does not exist yet; its brief has no title field.
- The TeamOS connector and the index (AIAD-136, AIAD-145). They compare page IDs only.
- Other `title` columns, for example `core.document.title` for shared, not excluded pages (architecture §9).
- Changes to `docs/backlog/items/AIAD-135.md` (the Orchestrator records the decision there).

## Done when
- [ ] Acceptance checks:
  - Given the migrated database, when `app.excluded_page` is inspected, then it has no `title` column; given a downgrade of this revision, then the column is back (nullable, with the 0013 CHECK), and `upgrade head` works again.
  - Given an Admin, when the Admin posts a body with `title`, then the API returns 422 and stores nothing; when the Admin lists the pages, then each item has `pageId` and `addedAt` only.
  - Given an import file with a line `<pageId> <text>`, when `aiad excluded-pages import` runs, then it exits 1, names the line number, does not print the text and writes nothing.
  - `docs/api/openapi.yaml` has no `title` for the excluded pages, and the POST request body schema has `additionalProperties: false`. `docs/tasks/AIAD-222.md` shows the format `<pageId>`.
- [ ] End-to-end check: `cd backend && uv run alembic heads && uv run pytest -q tests/admin/test_excluded_pages.py tests/db/` (one head; tests green, the downgrade test included)
- [ ] Tests named with the requirement IDs, coverage >= 80% on changed lines, lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the Tech Lead merges (risk:high).
- [ ] Item AIAD-262 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
