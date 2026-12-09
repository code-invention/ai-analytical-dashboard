---
key: AIAD-447
type: task
title: "Test helper seed_credentials: refuse a missing base_url for a source
  without a fixed host"
status: backlog
parent: AIAD-360
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
`backend/tests/admin/credentials_helper.py` (lines 27-29) accepts `base_url=None` for a source without a fixed host (MOCO, Jira) and then stores `{"baseUrl": null}`. The connect endpoint answers 422 for that input. All current callers pass a valid URL. The helper raises a clear error when `fixed_base_url(source) is None and base_url is None`, so that test set-ups cannot drift from what the endpoint allows.

Source: PR #337 review (APPROVE on 7b7de687), finding 2 (optional). Requirements: REQ-002, REQ-070 · Not planned in a sprint (nit, tests only; no brief). AIAD-434 changes the same test files: do it in AIAD-434 if that is simpler, and close this item there.

## Areas likely touched
- `backend/tests/admin/credentials_helper.py` and its test

## Acceptance checks
- Given a source without a fixed host and no `base_url`, when a test calls `seed_credentials`, then it raises before it writes (REQ-002).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #337 review
