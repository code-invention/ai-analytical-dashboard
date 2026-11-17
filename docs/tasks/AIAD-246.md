# AIAD-246: Promote unblocked tasks to ready; close risk:high items on merge; sprint-review hint only at sprint end

**Story:** AIAD-76 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:medium. Changes the tracker script and the agent process files. No workflow, deploy or settings change.
**Depends on:** none
**Branch:** `chore/AIAD-246-promote-unblocked-tasks` off `development`

## Goal
After PRs #45 and #46, the tracker had no `ready` items, and `/sprint` found no work (Tech Lead, 2026-11-17). There are three causes:
1. No step moves a task from `backlog` to `ready` when its dependencies are done. The planner does it only at planning time.
2. `/sprint` moves an item to `done` only for `risk:low` and `risk:medium`. A `risk:high` item stays `in_review` after the Tech Lead merges it, for example AIAD-115 after PR #45. Its dependants then stay blocked.
3. `/sprint` always ends with "Run `/sprint-review <n>`". But a sprint spans many `/sprint` runs.

## Changes
- `scripts/backlog.mjs promote [--dry-run] --by <agent>`: moves each `backlog` task to `ready` when all keys in its `## Dependencies` section are `done`, its brief exists and no `origin` branch contains `/<KEY>-`.
- `parseArgs`: a flag followed by another flag is a boolean (`--dry-run --by x`).
- `/sprint`: step 1 picks from `ready` plus the dry-run list. Step 4 commits `done` with `promote` for every risk label. Step 5 prints the `/sprint-review` hint only when the sprint has no open tasks left.
- `work-tracker` skill, markdown adapter and planner: document `promote`.
- Bookkeeping: AIAD-115 to `done` (PR #45 merged on 2026-11-17), then `promote`.

## Done when
- [ ] `npm test --prefix scripts` passes, with tests for `promote`.
- [ ] `node scripts/backlog.mjs check`, `trace.mjs --phase 3` and `validate-project.mjs` pass.
- [ ] AIAD-115 is `done`, and the tasks it unblocks are `ready`.
