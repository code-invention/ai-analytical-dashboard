---
key: AIAD-296
type: task
title: Tech Lead updates docs/prd.md merge-rule lines to match ADR-014 amendment
status: backlog
parent: AIAD-96
labels:
  - risk:low
  - docs
---
## Goal
`docs/prd.md` (owned by the Tech Lead) still states the old merge rule. The Tech Lead updates lines 44, 390, 393 and 394 to match the ADR-014 amendment (AIAD-294): agents merge PRs after the merge checklist, and the Tech Lead merges PRs that change a Tech Lead merge path.

## Areas likely touched
- `docs/prd.md` (Tech Lead only)

## Acceptance checks
- `docs/prd.md` agrees with `CLAUDE.md`, ADR-014 and `docs/requirements.md` on who merges a PR and who checks CI.

## Dependencies
- AIAD-294

## Log
- 2026-12-03 (orchestrator): created
