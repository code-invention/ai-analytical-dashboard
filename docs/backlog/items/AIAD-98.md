---
key: AIAD-98
type: task
title: Make trace.mjs skip gate-*.md when counting design
status: done
parent: AIAD-11
labels:
  - devops
  - risk:low
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/4
---
## Goal
`scripts/trace.mjs` counts every file in `project/decisions/`, including the gate packs, as design. The Gate 1 pack contains the full traceability table, so it mentions every REQ ID. Thus Gate 2 traceability shows false design coverage. Due before Gate 2.

## Areas likely touched
- `scripts/trace.mjs` (design index)
- `scripts/trace.test.mjs`

## Acceptance checks
- Given a `project/decisions/gate-*.md` file that mentions a REQ ID, when `node scripts/trace.mjs` runs, then the design index excludes that file, and the Design column does not show it.
- Given an ADR in `project/decisions/` that mentions a REQ ID, when `node scripts/trace.mjs` runs, then the Design column still shows the ADR.

## Dependencies
- None. Due before Gate 2 (review finding 8 on PR #3).

## Log
- 2026-11-10 (product-analyst): created
- 2026-11-10 (devops-engineer): done -> in_review
- 2026-11-10 (devops-engineer): in_review -> done
