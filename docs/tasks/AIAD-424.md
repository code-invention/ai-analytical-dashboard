# AIAD-424: TeamOS text checks: drop every cell with an at sign, stop the Team table read at 101 rows, make clean_section idempotent, and fix the database test markers

**Story:** AIAD-42 · **Requirement IDs:** REQ-077, REQ-011, REQ-005, REQ-091 · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 2921)
**Risk:** risk:high — it changes the personal-data check of the TeamOS Team table (REQ-077), the only guard against an email address in the wrong cell. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-399 is done)
**Branch:** `fix/AIAD-424-teamos-text-checks` off `development` · **Approx. changed lines:** 160 (tests included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-424.md`.

## Goal
A Team table cell that holds an at sign in any form is dropped. The Team table read stops after the header row and 100 rows. `clean_section` gives the same result when it runs twice. Each database test of the Notion database list has its own correct REQ marker and asserts what its name says.

## Context
- Files to change:
  - `backend/src/aiad/safe_text.py`:
    - `_EMAIL` (line 15, `[^\s@]+\s*@\s*[^\s@]+`) needs exactly one "@" with a character on each side, so `alex@@example.com`, `alex @@ example.com`, `ask alex@@example.com`, `@example.com` and `alex@` pass `clean_cell`. Mentions lose their leading "@" before the check (AIAD-399), so any "@" left in a cell is typed. New rule in `clean_cell`: drop the cell when its NFKC form holds "@" anywhere (NFKC maps "＠" and "﹫" to "@"). Remove `_EMAIL` if nothing else uses it.
    - `clean_section` (lines 25-62) and `_kept_joiner` (line 18): `_kept_joiner` checks the neighbours of a ZWJ or ZWNJ in the unfiltered text, so `"a‍\x07"` gives `"a‍"` and then `"a"`. Filter the other dropped characters first, then decide each ZWJ and ZWNJ on the filtered string.
  - `backend/src/aiad/connectors/teamos/connector.py`: `_read_blocks` (lines 238-267) gets a keyword parameter `max_blocks: int | None = None`; it stops when it has that many blocks and sets the cut flag. `_team_rows` (line 294) calls it with `max_blocks=MAX_TEAM_ROWS + 1` (`MAX_TEAM_ROWS` in `safe_text.py`, line 11; the API keeps the header and 100 rows). With `PAGE_SIZE` 100 that is at most two calls, not five (REQ-011 request budget).
  - Tests:
    - `backend/tests/test_safe_text.py`: add the five inputs above and "＠", "﹫" forms to `test_req077_email_forms_with_spaces_and_other_at_signs_are_dropped`; add `"a‍\x07"` to `test_req077_the_function_is_idempotent`.
    - `backend/tests/connectors/teamos/test_team_table.py`: a Team table of 300 rows makes at most two block-children calls for the table (count the calls on the fake client) and keeps 100 rows.
    - `backend/tests/admin/test_teamos_databases.py` (about lines 130-151): remove the duplicate `@pytest.mark.req("REQ-091")` line of the access-rejected test; put `@pytest.mark.req("REQ-091")` back on `test_req091_list_is_sorted_with_parents_and_holds_nothing_of_excluded_databases`; change the assert `"401" not in response.json()["message"]` to `str(status) not in ...` for each parametrized status.
  - `docs/api/openapi.yaml`: only if a description states the old cell rule (search for "email" near the Client 360 TeamOS schema); then state the new rule.
- Interfaces: `clean_cell`, `clean_section` and `team_table` keep their signatures. The API and the stored columns do not change. Stored Team rows that hold an "@" stay until the next sync of their page (AIAD-432 runs a full backfill on Dev).
- File overlap: AIAD-425 depends on this task and changes `connector.py`, `mapping.py` and `safe_text.py` too. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. ADR-008. Requirement text: `docs/requirements.md`, `### REQ-077`, `### REQ-011`, `### REQ-005`, `### REQ-091`.

## Constraints
- The check drops a whole cell; it never tries to repair it. The contact-email column stays unread.
- No new dependency (`unicodedata` is in the standard library).
- Until the Tech Lead decides AIAD-431, the verify hook needs `AIAD_TEST_DATABASE_URL` for the coverage gate: run a local PostgreSQL 16 as CI does.
- Synthetic data only (ADR-008). The repository is public: use `example.com` and invented names only; no real tenant, client or person name, no real ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- Any change of how the Team table is found or which columns are read. The Tech Lead confirms the real table format in AIAD-427; if the answer differs from the build, the Orchestrator files a new task.
- Nested list lines of the page sections (AIAD-425).
- A backfill on Dev (AIAD-432, external).

## Done when
- [ ] Given a Team table cell with `alex@@example.com`, `alex @@ example.com`, `ask alex@@example.com`, `@example.com`, `alex@`, a full-width "＠" or "﹫", when the sync reads the page, then that cell is dropped and the other cells of the row stay (REQ-077).
- [ ] Given a Team table with 300 rows, when the sync reads it, then it makes at most two calls for the table and stores 100 rows (REQ-011, REQ-005).
- [ ] Given `"a‍\x07"`, then `clean_section(clean_section(x)) == clean_section(x)` (REQ-077).
- [ ] Each test of `test_teamos_databases.py` has its own REQ marker once; the status assert checks the status of its case (REQ-091).
- [ ] Tests carry `@pytest.mark.req(...)`, so `node scripts/trace.mjs` links them; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/test_safe_text.py tests/connectors/teamos tests/admin/test_teamos_databases.py` with `AIAD_TEST_DATABASE_URL` set.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-424 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
