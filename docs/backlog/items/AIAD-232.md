---
key: AIAD-232
type: task
title: Check whether the claude.yml review job runs hooks from the PR checkout
status: in_review
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1447
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/52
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

## Finding
No workflow change is needed. Claude Code reads hooks from `.claude/settings.json`, but on pull requests `claude-code-action` restores `.claude/`, `.mcp.json` and `.claude.json` from the PR base branch before it starts Claude and keeps the PR copies under `.claude-pr/` for reference only. A PR cannot change the hooks that the `review` job runs. Source: https://github.com/anthropics/claude-code-action/blob/main/docs/security.md (restore of configuration paths). Caveats: documentation only, not tested in a live run; a base-branch hook that calls a repo-relative script runs the PR's version of it (current hooks call only `.claude/hooks/*.sh`, so this does not apply today); `CLAUDE.md` is not in the restore list. ADR-014 residual risk is updated.

## Dependencies
- None.

## Log
- 2026-11-11: created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (devops-engineer): ready -> in_progress
- 2026-11-17 (devops-engineer): in_progress -> in_review
