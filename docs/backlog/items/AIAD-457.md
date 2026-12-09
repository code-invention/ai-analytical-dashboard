---
key: AIAD-457
type: bug
title: "Upload: a request cancelled during the rename can leave a stored file
  without a row; the failed-commit test name is wrong"
status: backlog
parent: AIAD-58
labels:
  - backend
  - risk:high
estimate: S
---
Environment: code review of PR #362 (AIAD-196, second review, APPROVE on 66485390); `development` at 80e04090. Not reproduced (the review found it by reading the code).

## Steps to reproduce
1. Upload a CSV or XLSX file as a Management user (`POST /api/uploads`).
2. Cancel the request while `await anyio.Path(partial).replace(final)` runs (`backend/src/aiad/uploads/routes.py`, line 98).

## Expected / Actual
Expected: a rejected or cancelled upload leaves no file and no row (OQ-33 retention).
Actual: the rename runs before the `try` that removes `final` on an error. The rename can finish while the coroutine still raises. The `.part` file is gone, so the `finally` removes nothing. The `<hex>.<kind>` file then has no `app.upload` row, and the row-driven cleanup never deletes it. The file can hold personal data. The window is narrow, because anyio shields the thread wait.

Also: the test `test_req046_a_failed_commit_leaves_no_file_and_no_row` (`backend/tests/uploads/test_upload.py`, line 345) lets the real commit run and then raises. The row is committed, and the test checks only that no file is left.

Suggested fix: move the rename into the `try` (for example a sync `partial.replace(final)`), and add a `[REQ-046]` test for a request that is cancelled during the rename. Rename the failed-commit test to `..._leaves_no_file`, or raise inside the `async with` so that the transaction rolls back, and assert 0 rows in `app.upload`.

Not in this item: an audit event for uploads. The engineer left it out of AIAD-196 (PR body: "can follow with the mapping step", AIAD-197). It is not a review finding.

Severity: minor (narrow window; no data leaves the tenant folder)

Linked story: AIAD-58, requirements: REQ-046

Source: PR #362 review round 2, findings 1 and 2 (non-blocking). Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/src/aiad/uploads/routes.py`
- `backend/tests/uploads/test_upload.py`

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #362 review (round 2, findings 1 and 2)
