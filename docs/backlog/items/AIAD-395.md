---
key: AIAD-395
type: task
title: "Close two test gaps of the eval grader and the eval seed (PR #257 review)"
status: backlog
labels:
  - backend
  - risk:low
estimate: S
rank: 4075
---
## Goal

## Areas likely touched

## Acceptance checks

## Dependencies

## Log
- 2026-12-07 (backend-engineer): created
- 2026-12-07 (backend-engineer): Two non-blocking nits from the final review of PR #257: (1) the RuntimeError branch of refresh_planted_chunk (a missing pg00001#0) has no test. (2) The UPDATE in refresh_planted_chunk relies on RLS only: add an explicit tenant_id = 'eval' filter and a test for it. Key AIAD-395 chosen because PR #265 uses AIAD-355 to AIAD-394.
