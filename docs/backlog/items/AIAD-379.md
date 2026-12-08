---
key: AIAD-379
type: task
title: "Amend ADR-009 for OAuth: token storage, refresh, state and the data flow
  (solution-architect)"
status: done
parent: AIAD-361
labels:
  - docs
  - risk:high
  - sprint-2
estimate: S
rank: 327
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/274
---
## Goal
An approved amendment of ADR-009 says how AIAD stores, refreshes and revokes OAuth tokens and how the OAuth data flow runs, so that the Notion OAuth build can start.

Brief: [docs/tasks/AIAD-379.md](../../tasks/AIAD-379.md) · Requirements: REQ-096, REQ-097, REQ-002, REQ-068 · Risk: risk:high · Estimate: S · Sprint: 2 (rank 327) · Branch: `feat/AIAD-379-adr-009-oauth-tokens` · Approx. lines: 150 · Tokens: ≈0.5M

## Areas likely touched
- `templates/adr.md`

## Acceptance checks
- The amendment PR is open, names every decision above, and links REQ-096 and REQ-097.
- The Tech Lead approves and merges it (Tech Lead merge path). Then this item moves to `done`, and the Notion OAuth task can be promoted.

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
- 2026-12-08 (orchestrator): ready -> in_progress
- 2026-12-08 (orchestrator): in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
