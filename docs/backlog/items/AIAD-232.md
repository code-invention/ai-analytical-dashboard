---
key: AIAD-232
type: task
title: Check whether the claude.yml review job runs hooks from the PR checkout
status: in_progress
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1447
---
## Goal
Find out whether `claude-code-action` in the `review` job runs `.claude/settings.json` hooks from the PR checkout, and propose a fix if it does.

Brief: [docs/tasks/AIAD-232.md](../../tasks/AIAD-232.md) · Sprint: 1 · Branch: `ci/AIAD-232-review-job-hooks`

## Areas likely touched
- `.github/workflows/claude.yml` (only if a change is necessary)
- ADR-014 residual risk

## Acceptance checks
- The answer is recorded on this item, with the source.
- If the hooks run: a proposal to the Tech Lead and an updated ADR-014 entry.

## Dependencies
- None.

## Log
- 2026-11-11: created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (devops-engineer): ready -> in_progress
