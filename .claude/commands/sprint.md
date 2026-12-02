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
   Pick the batch so that its PRs can merge together (AIAD-293):
   - Read "Areas likely touched" in each brief. Do not put two tasks that change the same files into one batch.
   - Give each task that needs a migration its revision number now, chained in the planned merge order: the first task follows the head on `development`, the next task follows the first, and so on. Write the number and its `down_revision` into the delegation message.
   - Tell each engineer to merge `origin/development` into the branch and to run the full test suite (including `tests/compliance`) just before opening the PR.
3. When each PR opens, delegate review to code-reviewer. Loop fixes until APPROVE and CI is green.
4. Close and merge the batch through a merge train (AIAD-293). Only the session that runs `/sprint` merges or updates PR branches. No other agent merges while a train is open.
   - Wait until every PR of the batch has APPROVE on its last code commit and green CI, or until the remaining PRs are blocked. A PR that needs more fix rounds goes to the next train.
   - On each PR branch: merge `origin/development` (a merge commit, never a rebase or force-push), then move the item to `done`. Push.
   - Build the train: a branch `train/<date>-<letter>` from `origin/development` that merges each PR branch in the planned merge order. Put `risk:high` PRs first, then `risk:medium`, then `risk:low`. On the train, run `promote` with the label `sprint-<n>`. If it changes items, commit that change on the last PR branch of the train, push it, and merge that branch into the train again. Fix migration chains on the PR branches, not on the train.
   - Push the train and open it as a draft PR into `development` titled "train: CI check for #a + #b (do not merge)". Wait for CI to be green on the train head and on every PR head. If CI is red, find the PR that breaks it, take it out of the train (fix it for the next train), and build the train again.
   - Then merge, in the train order, with no update round between the merges:
     - `risk:high`: do NOT merge, and do not report the PR as approved. Give the Tech Lead the exact merge order. The Tech Lead's merge is the approval (ADR-014). If the Tech Lead closes a PR, build the train again without it.
     - `risk:low` / `risk:medium`: squash-merge it when its turn comes, right after the Tech Lead's merge before it.
   - After the last merge, `git diff --quiet origin/development <train head>` must succeed. Then close the train PR, delete the train branch, and confirm the Dev deploy succeeded. If the trees differ (a PR changed or merged out of order), stop and rebuild a train for the PRs that are left.
   A batch of one PR needs no train. Use the AIAD-285 check for it: the PR head contains the current `origin/development` (`git merge-base --is-ancestor origin/development <headRefOid>`), CI is green on that `headRefOid`, and `headRefOid` did not change before the merge. GitHub cannot enforce this on this repository (private, GitHub Free), so these rules are the only control.
   Never merge into `main`.
5. Print a sprint status: done, in review, waiting for the Tech Lead (high risk), blocked, open external tasks, token spend vs cap. Then end with one of these lines (external tasks do not count):
   - Every task of sprint <n> is `done`: "Sprint <n> is complete. Run `/sprint-review <n>` to write the sprint review for the Tech Lead."
   - No candidates are left, but tasks are still `in_progress` or `in_review`: "Sprint <n> has no tasks left to start. It waits for: <keys and PRs>. Run `/sprint-review <n>` when they are merged."
   - No candidates are left, nothing is in progress or in review, but tasks are still `backlog`: they are blocked (by an `external` task, a missing brief or an unknown dependency). Name each blocked task and its blocker, and ask the Tech Lead to unblock them or to close the sprint. Do not tell the Tech Lead to run `/sprint` again.
   - Otherwise: "Run `/sprint` again to continue sprint <n> (<count> tasks left to start)." Also name the blocked tasks, if there are any.
