---
key: AIAD-463
type: task
title: "TeamOS nested lines: assert the page ID in the REQ-077 warning, test a
  budget that runs out in a paginated child read, pin the continuation indent"
status: backlog
parent: AIAD-42
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
Non-blocking findings of the PR #373 review (AIAD-425, APPROVE on 032fdd69):
1. Finding 1 (REQ-077): the log test checks only the key names of the warning, not the value of `page_id` (`backend/tests/connectors/teamos/test_project_sections.py` line 338). A log of the block ID instead (`connector.py` line 281) still passes. Assert that `warnings[0]["page_id"]` equals the normalized project page ID, and that the child block ID is not in the warning.
2. Finding 2: no test covers a budget that runs out during a paginated child read (`backend/src/aiad/connectors/teamos/connector.py` line 274). Every test child answers `has_more: False`. Add a test where one child answers `has_more: True` with a cursor on every page, and assert 5 calls in total and that the child lines read so far are kept.
3. Finding 3 (nit): a continuation line of a nested list item gets four spaces (`backend/src/aiad/connectors/teamos/mapping.py` line 228), but `clean_section` cuts every indent of two or more spaces to two. Use `_JOIN + "  "`, or add a test that pins the current behaviour. Do not change `clean_section`.

Source: PR #373 review, findings 1 to 3. Requirements: REQ-077, REQ-005, REQ-030 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`
- `backend/tests/connectors/teamos/test_project_sections.py`

## Acceptance checks
- Given a 403 on a child read, then the warning holds the project page ID and no block ID (REQ-077).
- Given a child read that pages without end, then the connector stops at 5 calls per project page and keeps the lines read so far (REQ-005).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #373 review (findings 1 to 3)
