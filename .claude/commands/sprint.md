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
   - Read "Areas likely touched" in each backlog item and the files listed in the brief's Context. Do not put two tasks that change the same files into one batch. If neither lists files, do not batch the task.
   - Set the **merge order** of the batch now: `risk:high` tasks first, then `risk:medium`, then `risk:low`; inside one risk label, plan priority. Step 4 uses this same order for the train.
   - Give each task that needs a migration its revision number now, chained in the merge order: the first task follows the head on `development`, the next task follows the first, and so on. Write the number and its `down_revision` into the delegation message.
   - If the merge order changes after APPROVE (the reviewer raises a risk label, or a PR leaves the batch), fix the migration chain on each PR branch that it affects. That fix is a code change: it needs a new review and green CI, and the PR moves to the next train.
   - Tell each engineer to merge `origin/development` into the branch and to run the full test suite (including `tests/compliance`) just before opening the PR.
3. When each PR opens, delegate review to code-reviewer. Loop fixes until APPROVE and CI is green.
4. Close and merge every PR (AIAD-293). Only the session that runs `/sprint` merges or updates PR branches. No other agent merges while a train is open.
   Close each PR for every risk label, also in a batch of one PR. After APPROVE:
   - Merge `origin/development` into the PR branch (a merge commit, never a rebase or force-push), so that `promote` sees the current tracker state. Then move the item to `done`.
   - Run `promote` with the label `sprint-<n>` as the last tracker change, so the tasks that the merge unblocks become `ready`. In a batch of one PR, commit it on the PR branch in the same change as the `done` move. In a train, run it on the train (see below). Push and wait for CI to be green.
   - In a batch of one PR: if `development` moves before the merge, do this again: merge `origin/development` into the branch, run `promote` again and commit any change, so the `done` and `promote` commit stays the last tracker change. Push, wait for CI, and check again. A PR in a train never gets this update round: use the checks of the train instead.
   **A batch of one PR** needs no train. Use the AIAD-285 check (`code-host` skill) and merge with `gh pr merge <n> --squash --match-head-commit <headRefOid>`. For a `risk:high` PR, run the same check before you ask the Tech Lead to merge it, and tell the Tech Lead if the branch is behind. After the Tech Lead's merge, check that the merged head is the checked `headRefOid`.
   A PR that changes `.github/workflows/` always merges as a batch of one, because the agent token cannot push a train with workflow changes (ADR-014).
   **A batch of two or more PRs** merges through a merge train. Trade-off: CI runs only on the train head. The `development` states between the merges are train commits without their own CI run, and each of them deploys to Dev.
   - Wait until every PR of the batch has APPROVE on its last code commit and green CI, or until the remaining PRs are blocked. A PR that needs more fix rounds goes to the next train.
   - Build the train: record the **train base** (the SHA of `origin/development`), then create a branch `train/<date>-<letter>` from it that merges each PR branch in the merge order of step 2. On the train, run `promote` with the label `sprint-<n>`. If it changes items, commit that change on the last PR branch of the train, push it, and merge that branch into the train again. Fix migration chains on the PR branches, not on the train. For each PR, record its head SHA and the **train commit** after its last merge into the train.
   - Push the train and open it as a draft PR into `development` titled "train: CI check for #a + #b (do not merge)". Wait for CI to be green on the train head and on every PR head. If CI is red, find the PR that breaks it, take it out of the train (fix it for the next train), and build the train again.
   - Then merge in the train order, with no update round between the merges. Fetch, then check before you merge the PR at position k:
     - `git diff --quiet origin/development <train commit of PR k-1>` succeeds (the train base for k=1).
     - `git log --format=%s <train base>..origin/development` lists only the squash merges of PRs 1..k-1 of this train.
     - The PR's `headRefOid` is its recorded head SHA.
     - `git merge-tree --write-tree origin/development <recorded head SHA>` succeeds and prints the same tree as `git rev-parse <train commit of PR k>^{tree}`.
     - `risk:low` / `risk:medium`: merge with `gh pr merge <n> --squash --match-head-commit <recorded head SHA>`.
     - `risk:high`: do NOT merge, and do not report the PR as approved. Give the Tech Lead the PR, its recorded head SHA and the exact merge order. The Tech Lead's merge is the approval (ADR-014). After the Tech Lead's merge, check that the merged head is the recorded head SHA.
   - After every merge, fetch and check the progress: after the PR at position k, `git diff --quiet origin/development <train commit of PR k>` must succeed. If a check fails, or if a head changed, stop before the next merge and tell the Tech Lead. Then build a new train for the PRs that are not merged yet, from the new `development`.
   - If a train stops early, `development` stays on a state without its own CI run. Wait for green push CI on `development` before you build the next train or merge anything else. If it is red, tell the Tech Lead.
   - Limit for the wait on the Tech Lead: if the Tech Lead has not merged the `risk:high` PRs at the front of the train by the end of the `/sprint` session (at the latest the same day), build a new train with only the `risk:low` and `risk:medium` PRs and merge them. The `risk:high` PRs go to the next train. A PR whose migration chain depends on a dropped PR also leaves the train. Tell the Tech Lead that the old merge order is cancelled: a dropped `risk:high` PR merges only after the AIAD-285 check or in a later train. A train with no `risk:high` PR merges straight through.
   - Every time you build a new train, the old `promote` commit is stale. On the PR branch that holds it, add a new commit that undoes it (`git revert`, no history rewrite), then run `promote` on the new train as above.
   - After the last merge, close the train PR, delete the train branch, and confirm the Dev deploy succeeded.
   Never merge into `main`.
5. Print a sprint status: done, in review, waiting for the Tech Lead (high risk), blocked, open external tasks, token spend vs cap. Then end with one of these lines (external tasks do not count):
   - Every task of sprint <n> is `done`: "Sprint <n> is complete. Run `/sprint-review <n>` to write the sprint review for the Tech Lead."
   - No candidates are left, but tasks are still `in_progress` or `in_review`: "Sprint <n> has no tasks left to start. It waits for: <keys and PRs>. Run `/sprint-review <n>` when they are merged."
   - No candidates are left, nothing is in progress or in review, but tasks are still `backlog`: they are blocked (by an `external` task, a missing brief or an unknown dependency). Name each blocked task and its blocker, and ask the Tech Lead to unblock them or to close the sprint. Do not tell the Tech Lead to run `/sprint` again.
   - Otherwise: "Run `/sprint` again to continue sprint <n> (<count> tasks left to start)." Also name the blocked tasks, if there are any.
