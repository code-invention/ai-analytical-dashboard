# AIAD-413: Close the test and contract gaps of the Notion database list and link API

**Story:** AIAD-356 · **Requirement IDs:** REQ-091, REQ-057, REQ-067, REQ-070 · **Labels:** backend · **Estimate:** M · **Sprint:** not planned (rank 2911)
**Risk:** risk:low — Tests, OpenAPI text and one logger level. No write, no migration, no auth or production configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-409 (same files)
**Branch:** `test/AIAD-413-notion-link-gaps` off `development` · **Approx. changed lines:** 250 (mostly tests) · **Tokens:** ≈1.0M
**Planned:** 2026-12-08 (planner), from the PR #288 review (AIAD-371, head 4d99b1a): findings 1, 2, 3, 4 and 6, and open point 6. Finding 5 is AIAD-409.

## Goal
`GET /api/admin/connectors/teamos/databases` and `POST /api/admin/connectors/teamos/resolve-link` have a test for each failure branch and a test for REQ-067. The OpenAPI text matches the responses. The `httpx` logger writes no request line at INFO.

## Context
Tests: `backend/tests/admin/test_teamos_databases.py` (it has a fake Notion transport that records every call). Code: `backend/src/aiad/connectors/teamos/connector.py` (`list_databases`, `_database_info`, `read_database`, about lines 130-192) and `backend/src/aiad/admin/connectors.py` (the two routes, about lines 720-815).

1. **Title (test at about line 187).** The Done-when of AIAD-371 says that resolve-link returns "the database ID and title". The test checks only `id`. Also assert `response.json()["title"]`.
2. **REQ-067.** Add a test tagged `@pytest.mark.req("REQ-067")` that runs the list and the resolve-link calls, and asserts that every recorded call is a GET or a POST to `/v1/search` (0 write calls to the source). REQ-005 (sync of TeamOS properties) stays traced by the sync tests: these Admin endpoints do not sync. Say so in the PR body.
3. **`parentTitle` (`docs/api/openapi.yaml`, about line 1117).** The text says that the field "is left out after 50 parent reads". The code sends `null`, and the field is required and nullable. New text: "null when the parent is not a page, or after 50 page reads".
4. **Resolve-link 422 (`docs/api/openapi.yaml`, about lines 1165-1176).** A body that fails the Pydantic model (no `url`, a `url` over 2048 characters, an extra field) also answers 422, but as `application/problem+json` from `problem_details_handler`, without `failureClass`. Document the 422 with both media types: the link failure under `application/json` (add `required: [title, status, failureClass, message]`) and `#/components/schemas/Problem` under `application/problem+json`.
5. **Failure branches without a test.** One parametrized case each is enough:
   - a link that points to an excluded page ID itself (`read_database`, about line 175): 422 `excluded_page`, and no call to Notion (REQ-057);
   - a database answer whose `object` is not `database`, or that is in the trash or archived (about lines 184-188): 422 `not_readable`;
   - a database in the search result that is in the trash or archived (`_database_info`, about line 158): not listed, and counted in `skipped` (REQ-091);
   - an unexpected exception in resolve-link: 502, and the log line holds the class name only (REQ-070).
6. **httpx logger.** `configure_logging` in `backend/src/aiad/logging.py` (about line 211) already sets `uvicorn.access` to WARNING. Set `logging.getLogger("httpx")` to WARNING in the same place. The JSON formatter already drops the URL, so this is defence in depth. Add a test in `backend/tests/test_logging.py`.

- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-091`, `### REQ-057`, `### REQ-067`, `### REQ-070`.

## Constraints
- If a new test finds a defect, fix it in this PR only when the fix is small (under 30 lines). Otherwise stop, and file a bug with the `work-tracker` skill.
- Synthetic Notion IDs and titles only. No new dependency. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- The 401 mapping of the link flow: AIAD-409.
- A 401 on the database list (it answers 502).
- Any frontend change.

## Done when
- [ ] The resolve-link pass test asserts the `id` and the `title` (REQ-091).
- [ ] A test tagged REQ-067 proves that the two endpoints send only GET requests and POST `/v1/search` to Notion.
- [ ] Tests cover the four failure branches of item 5 (REQ-057, REQ-091, REQ-070).
- [ ] `docs/api/openapi.yaml`: the `parentTitle` text says null; the resolve-link 422 documents both bodies, and the link failure schema has a `required` list.
- [ ] Given `configure_logging()`, then the `httpx` logger level is WARNING (REQ-070).
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_teamos_databases.py tests/test_logging.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-413 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
