---
description: Run a build sprint - pick ready work items and implement them in parallel, review, and merge
argument-hint: "[max parallel tasks, default 2]"
---
Use the orchestrator subagent. Gate 3 (or the PoC kickoff gate) must be approved.

1. Find the candidates with the `work-tracker` skill, on an up-to-date `development`:
   - Run `promote` as a dry run. It lists the `backlog` tasks whose dependencies are all `done`, that have a brief and that have no branch yet. These tasks are unblocked, but no merge has promoted them yet.
   - Query the items in state `ready`.
   The candidates are both lists, ordered by plan priority. Report every task that the dry run skipped for a missing brief to the planner. Tasks with the `external` label are work for people: do not delegate them, list them in the status.
2. Pick up to $ARGUMENTS independent tasks (2 if no number was given). The first commit on a task's branch moves it to `in_progress` (from `ready` or `backlog`), so picking a task needs no separate push. For each, delegate to backend-engineer, frontend-engineer or devops-engineer by tag, passing only the brief path `docs/tasks/<KEY>.md` so each starts in a fresh context. Run independent tasks in parallel, each in its own git worktree under `.worktrees/<branch>` (git-ignored), branched from `development`.
   A task that changes `.github/workflows/` ends with a local commit, because the agent token has no Workflows permission (ADR-014): ask the Tech Lead to push the branch, then open the PR. The same applies to every review fix on such a branch (step 3 and `/fix-review`).
3. When each PR opens, delegate review to code-reviewer. Loop fixes until APPROVE and CI is green.
4. Close the item, for every risk label: after APPROVE, move the item to `done` and run `promote` in the same change, so the tasks it unblocks become `ready` when it merges (markdown tracker: as the last commit on the PR branch, then wait for CI to be green on it).
   Then merge, by risk label (the reviewer may have raised it):
   - `risk:low` / `risk:medium`: merge (squash) into `development`, confirm the Dev deploy succeeded.
   - `risk:high`: do NOT merge, and do not report the PR as approved. Ask the Tech Lead to review and merge it on the code host; the Tech Lead's merge is the approval (ADR-014). The `done` move reaches `development` only with that merge; if the Tech Lead closes the PR, nothing changes.
   Never merge into `main`.
5. Print a sprint status: done, in review, waiting for the Tech Lead (high risk), blocked, external tasks for people, token spend vs cap.
   A sprint spans many `/sprint` runs. The current sprint is the `sprint-<n>` label on the tasks you picked.
   - If no task with that label is left in `backlog` or `ready`, or the Tech Lead said the sprint is over, end with: "Sprint <n> has no open tasks left. Run `/sprint-review <n>` to write the sprint review for the Tech Lead."
   - Otherwise end with: "Run `/sprint` again to continue sprint <n> (<count> tasks left)."
