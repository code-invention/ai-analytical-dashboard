---
key: AIAD-293
type: task
title: Merge PR batches through a merge train instead of one update round per PR
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/176
---
## Goal
On 2026-12-02, 8 approved PRs waited about 10 minutes of CI each, one after the other: every merge put the other PRs behind `development` (AIAD-285). The Tech Lead asked for a faster process that keeps the protection.
Merge a batch of approved PRs through a merge train: one branch from `development` with all the PRs, one CI run, then the merges in a fixed order with no update round between them. Also prevent the clashes that made PRs red after an update (migration numbers, shared files, the PII inventory check).

Brief: [docs/tasks/AIAD-293.md](../../tasks/AIAD-293.md) · Sprint: 2 · Branch: `docs/merge-train-process`

## Areas likely touched
- `.claude/commands/sprint.md` (steps 2 and 4), `.claude/skills/code-host/SKILL.md` (AIAD-285 rule)

## Acceptance checks
- `/sprint` step 2 tells the orchestrator to avoid shared files in a batch, to give out chained migration numbers at task start, and to have engineers merge `development` and run the full suite before the PR opens.
- `/sprint` step 4 closes every PR (`done`, `promote`), also in a batch of one, and describes the train: build, draft PR, CI, one merge order with step 2, pinned PR heads, the tree check after every merge, the limit for the wait on the Tech Lead, and the rebuild when CI is red or a PR changes.
- The code-host skill allows a PR of a green train to merge behind `development` in the train order, and keeps the AIAD-285 check for a batch of one PR.
- The process was used once by hand on 2026-12-02 (train PR #175: #165, #170, #172; `development` equal to the train tree after the merges).

## Dependencies
- AIAD-285

## Log
- 2026-12-02 (orchestrator): created
- 2026-12-02 (orchestrator): backlog -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
