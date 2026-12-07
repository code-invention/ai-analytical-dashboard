---
key: AIAD-392
type: task
title: Connect Jira with OAuth as the AIAD service user (stage 3, deferred)
status: backlog
parent: AIAD-362
labels:
  - backend
  - frontend
  - risk:high
estimate: M
rank: 5030
---
## Goal
**Deferred (stage 3).** An Admin connects Jira by signing in to Atlassian as the AIAD service user of the tenant (OQ-52 a), with the same state, storage, stop and token-end rules as Notion OAuth.

Brief: [docs/tasks/AIAD-392.md](../../tasks/AIAD-392.md) · Requirements: REQ-097, REQ-004, REQ-002, REQ-068 · Risk: risk:high · Estimate: M · Sprint: not planned (rank 5030) · Branch: `feat/AIAD-392-jira-oauth` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- See the brief.

## Acceptance checks
- The REQ-097 criteria for Jira pass with a fake Atlassian token endpoint.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_jira_oauth.py`

## Dependencies
- AIAD-390
- AIAD-384

## Log
- 2026-12-07 (planner): created
