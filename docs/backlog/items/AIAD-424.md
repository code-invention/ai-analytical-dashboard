---
key: AIAD-424
type: bug
title: "TeamOS text checks: drop every cell with an at sign, stop the Team table
  read at 101 rows, make clean_section idempotent and fix the database test
  markers"
status: done
parent: AIAD-42
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2921
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/344
---
Environment: dev; `development` at 1f74a57 (AIAD-398 merged in PR #311); AIAD-399 at PR #312 head cccb20c

## Steps to reproduce
1. In a TeamOS project page, put `alex@@example.com`, `alex @@ example.com`, `ask alex@@example.com`, `@example.com` or `alex@` in a cell of the Team table (AIAD-399). Run a sync.
2. Use a Team table with 300 rows. Count the Notion calls of the sync.
3. Call `clean_section("a‍\x07")`, then call `clean_section` on the result.
4. Read `backend/tests/admin/test_teamos_databases.py` (about lines 130-151).

## Expected / Actual
1. Expected: a cell that holds an "@" is dropped (REQ-077). Mentions lose their leading "@" before the check, so an "@" in a cell is always a typed one. Actual: `_EMAIL` in `backend/src/aiad/safe_text.py` (about line 15, `[^\s@]+\s*@\s*[^\s@]+`) needs exactly one "@" with a character on each side. The five inputs above pass `clean_cell` unchanged. The contact column is never read, but this check is the only guard against an address in the wrong cell.
2. Expected: the read stops after 101 rows, because the API keeps the header and 100 rows (REQ-011 request budget). Actual: `_read_blocks(table_id, lenient=True)` in `backend/src/aiad/connectors/teamos/connector.py` (about line 294) reads up to `MAX_LIVE_BLOCK_PAGES` (5 calls, 500 rows).
3. Expected: `clean_section` is idempotent, as its docstring says, so the stored value and the API value are the same. Actual: the first call gives `"a‍"`, the second gives `"a"`. `_kept_joiner` (about line 11) checks the neighbours in the unfiltered text. The text only gets shorter, so the effect is harmless.
4. Expected: each test has its own REQ marker. Actual: the access-rejected test has `@pytest.mark.req("REQ-091")` twice, and `test_req091_list_is_sorted_with_parents_and_holds_nothing_of_excluded_databases` lost its REQ-091 marker. The assert `"401" not in response.json()["message"]` (about line 147) checks "401" for the 403 and 404 cases too, so it proves nothing for them.

Fix direction:
- `clean_cell`: drop a cell whose NFKC form holds "@" (or "＠", "﹫") anywhere. Add the five inputs to `test_req077_email_forms_with_spaces_and_other_at_signs_are_dropped`. Update the OpenAPI text if it describes the rule.
- `_read_blocks`: a `max_blocks` parameter; the Team table read stops after 101 rows. A test counts the calls.
- `clean_section`: filter the other dropped characters first, then decide each ZWJ and ZWNJ on the filtered string. Add the input to `test_req077_the_function_is_idempotent`.
- Test markers: remove the duplicate line, put `@pytest.mark.req("REQ-091")` back on the list test, and assert `str(status) not in ...`.

Severity: minor (privacy guard and request budget; no known leak)

Linked story: AIAD-42, requirements: REQ-077, REQ-011, REQ-005, REQ-091

Risk: risk:high (personal data checks, REQ-077) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #312 review, round 2 findings 1 and 2; PR #311 review, round 2 finding 3 and round 3 finding 1; PR #300 review, round 1 findings 1 and 2.

Planning (2026-12-09): brief `docs/tasks/AIAD-424.md` · ≈160 lines · ≈1.3M tokens. The new cell rule drops a cell whose NFKC form holds "@" anywhere. Any change of how the Team table is found waits for AIAD-427 (Tech Lead) and is out of scope. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/src/aiad/safe_text.py` (`clean_cell`, `clean_section`, `_kept_joiner`).
- `backend/src/aiad/connectors/teamos/connector.py` (`_read_blocks` gets `max_blocks`; `_team_rows`).
- `backend/tests/test_safe_text.py`, `backend/tests/connectors/teamos/test_team_table.py`, `backend/tests/admin/test_teamos_databases.py`.
- `docs/api/openapi.yaml` only if a description states the old cell rule.

## Dependencies
- AIAD-399

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (backend-engineer): backlog -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (backend-engineer): PR https://github.com/code-invention/ai-analytical-dashboard/pull/344
- 2026-12-09 (orchestrator): in_review -> done
