---
key: AIAD-246
type: task
title: Promote unblocked tasks to ready; close risk:high items on merge;
  sprint-review hint only at sprint end
status: done
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-1
estimate: S
rank: 1460
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/49
---
## Goal
The tracker had no `ready` items after PRs #45 and #46: nothing promotes unblocked tasks, `risk:high` items never reach `done`, and `/sprint` always asks for a sprint review. Add `backlog.mjs promote` and use it in `/sprint`.

Brief: [docs/tasks/AIAD-246.md](../../tasks/AIAD-246.md) · Sprint: 1 · Branch: `chore/AIAD-246-promote-unblocked-tasks`

## Areas likely touched
- `scripts/backlog.mjs`, `scripts/backlog.test.mjs`
- `.claude/commands/sprint.md`, `.claude/skills/work-tracker/`, `.claude/agents/planner.md`

## Acceptance checks
- `promote` moves only backlog tasks with all dependencies done, a brief and no branch.
- AIAD-115 is `done`, and the tasks it unblocks are `ready`.

## Dependencies
- None.

## Log
- 2026-11-17 (claude-code): created
- 2026-11-17 (claude-code): backlog -> in_progress
- 2026-11-17 (claude-code): in_progress -> in_review
- 2026-11-17 (claude-code): in_review -> done
