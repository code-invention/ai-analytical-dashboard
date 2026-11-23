---
key: AIAD-232
type: task
title: Check whether the claude.yml review job runs hooks from the PR checkout
status: done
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
No workflow change is needed. Claude Code reads hooks from `.claude/settings.json`, but on pull requests `claude-code-action` restores nine paths from the PR base branch (`development`) before it starts Claude: `.claude`, `.mcp.json`, `.claude.json`, `.gitmodules`, `.ripgreprc`, `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` and `.husky`. It keeps the PR copies under `.claude-pr/` for reference only. A PR cannot change the hooks or the agent instructions that its own `review` job uses. Sources: [`restore-config.ts`](https://github.com/anthropics/claude-code-action/blob/cc98b3ae241b0fcfb6a42a2690751afffecb4452/src/github/operations/restore-config.ts) and [`run.ts`](https://github.com/anthropics/claude-code-action/blob/cc98b3ae241b0fcfb6a42a2690751afffecb4452/src/entrypoints/run.ts) at commit `cc98b3ae241b0fcfb6a42a2690751afffecb4452` (what `v1` resolved to on 2026-11-17). Evidence: the review run of this PR (2026-11-17, PR #52) backed up `.claude/`, `.mcp.json` and `CLAUDE.md` into `.claude-pr/`. Caveats: `@v1` floats, so a later release can change this. A base-branch hook that calls a repo-relative script runs the PR's version of it. Today `.claude/hooks/verify.sh` is the only hook that does this (it runs `scripts/project-config.mjs` and the `project/project.yaml` commands). It exits 0 for non-engineer agents first, and for engineer agents it exits 2 when `scripts/node_modules` is missing. The `review` job installs no script dependencies and starts no engineer subagent, so no PR code runs. The hooks are only as trusted as `development`, which has no branch protection. The Tech Lead accepted this risk on 2026-11-18 (ADR-014, open point 3). Other text that the reviewer reads from the checkout can still steer a review. ADR-014 residual risk is updated.

## Dependencies
- None.

## Log
- 2026-11-11: created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (devops-engineer): ready -> in_progress
- 2026-11-17 (devops-engineer): in_progress -> in_review
- 2026-11-18 (orchestrator): in_review -> done
