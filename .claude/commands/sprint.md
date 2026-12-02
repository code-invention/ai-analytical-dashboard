---
description: Run a build sprint - pick ready work items and implement them in parallel, review, and merge
argument-hint: "[max parallel tasks, default 2]"
---
Use the orchestrator subagent. Gate 3 (or the PoC kickoff gate) must be approved.

A sprint spans many `/sprint` runs, often in different sessions. The **current sprint** is the lowest `sprint-<n>` label that still has a task without the `external` label that is not `done`. Tasks with the `external` label are work for people: never delegate them, and list the open ones in the status.

1. Find the candidates with the `work-tracker` skill, on an up-to-date `development`. Use only tasks of the current sprint:
   - Run `promote` as a dry run with the label `sprint-<n>`. It lists the `backlog` tasks whose dependencies are all `done`, that have a brief and that have no branch yet. These tasks are unblocked, but no merge has promoted them yet.
   - Query the items in state `ready` with the label `sprint-<n>`.
   The candidates are both lists, ordered by plan priority. Report every task that the dry run skipped for a missing brief or an unknown dependency to the planner. If the current sprint has no candidates, start no task of the next sprint: go to step 5.
2. Pick up to $ARGUMENTS independent tasks (2 if no number was given). The first commit on a task's branch moves it to `in_progress` (from `ready` or `backlog`), so picking a task needs no separate push. For each, delegate to backend-engineer, frontend-engineer or devops-engineer by tag, passing only the brief path `docs/tasks/<KEY>.md` so each starts in a fresh context. Run independent tasks in parallel, each in its own git worktree under `.worktrees/<branch>` (git-ignored), branched from `development`.
   A task that changes `.github/workflows/` ends with a local commit, because the agent token has no Workflows permission (ADR-014): ask the Tech Lead to push the branch, then open the PR. The same applies to every review fix on such a branch (step 3 and `/fix-review`).
3. When each PR opens, delegate review to code-reviewer. Loop fixes until APPROVE and CI is green.
4. Close the item, for every risk label. After APPROVE:
   - Merge `origin/development` into the PR branch (a merge commit, never a rebase or force-push), so that `promote` sees the current tracker state.
   - Move the item to `done` and run `promote` with the label `sprint-<n>` in the same change, so the tasks it unblocks become `ready` when it merges (markdown tracker: as the last commit on the PR branch, then wait for CI to be green on it).
   Before every squash-merge (AIAD-285), check that the PR head contains the current `origin/development` and that CI is green on that head: `git fetch origin development <branch>`, read `headRefOid` again, then `git merge-base --is-ancestor origin/development <headRefOid>` must succeed, and `gh pr checks <n>` must show green for that `headRefOid`. Read `headRefOid` again just before the merge: it must not have changed. If `development` moved, merge it into the branch again (a merge commit), run `promote` again and commit any change so that the `done` and `promote` commit stays the last tracker change, push, wait for CI, and repeat the check. GitHub cannot enforce this on this repository (private, GitHub Free), so this rule is the only control. The same check applies when the Tech Lead merges a `risk:high` PR: tell the Tech Lead if the branch is behind.
   Then merge, by risk label (the reviewer may have raised it):
   - `risk:low` / `risk:medium`: merge (squash) into `development`, confirm the Dev deploy succeeded.
   - `risk:high`: do NOT merge, and do not report the PR as approved. Ask the Tech Lead to review and merge it on the code host; the Tech Lead's merge is the approval (ADR-014). The `done` move reaches `development` only with that merge; if the Tech Lead closes the PR, nothing changes.
   Never merge into `main`.
5. Print a sprint status: done, in review, waiting for the Tech Lead (high risk), blocked, open external tasks, token spend vs cap. Then end with one of these lines (external tasks do not count):
   - Every task of sprint <n> is `done`: "Sprint <n> is complete. Run `/sprint-review <n>` to write the sprint review for the Tech Lead."
   - No candidates are left, but tasks are still `in_progress` or `in_review`: "Sprint <n> has no tasks left to start. It waits for: <keys and PRs>. Run `/sprint-review <n>` when they are merged."
   - No candidates are left, nothing is in progress or in review, but tasks are still `backlog`: they are blocked (by an `external` task, a missing brief or an unknown dependency). Name each blocked task and its blocker, and ask the Tech Lead to unblock them or to close the sprint. Do not tell the Tech Lead to run `/sprint` again.
   - Otherwise: "Run `/sprint` again to continue sprint <n> (<count> tasks left to start)." Also name the blocked tasks, if there are any.
