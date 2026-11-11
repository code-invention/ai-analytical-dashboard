---
description: Run a build sprint - pick ready work items and implement them in parallel, review, and merge
argument-hint: "[max parallel tasks, default 2]"
---
Use the orchestrator subagent. Gate 3 (or the PoC kickoff gate) must be approved.

1. Query the tracker with the `work-tracker` skill for items in state `ready`, ordered by plan priority. Skip any task without a brief in `docs/tasks/<KEY>.md` and report it to the planner.
2. Pick up to $ARGUMENTS independent tasks (2 if no number was given). For each, delegate to backend-engineer, frontend-engineer or devops-engineer by tag, passing only the brief path `docs/tasks/<KEY>.md` so each starts in a fresh context. Run independent tasks in parallel, each in its own git worktree under `.worktrees/<branch>` (git-ignored), branched from `development`.
   A task that changes `.github/workflows/` ends with a local commit, because the agent token has no Workflows permission (ADR-014): ask the Tech Lead to push the branch, then open the PR. The same applies to every review fix on such a branch (step 3 and `/fix-review`).
3. When each PR opens, delegate review to code-reviewer. Loop fixes until APPROVE and CI is green.
4. Merge, by risk label (the reviewer may have raised it):
   - `risk:low` / `risk:medium`: move the item to `done` (markdown tracker: as the last commit on the PR branch, then wait for CI to be green on it), merge (squash) into `development`, confirm the Dev deploy succeeded.
   - `risk:high`: do NOT merge, and do not report the PR as approved. Ask the Tech Lead to review and merge it on the code host; the Tech Lead's merge is the approval (ADR-014).
   Never merge into `main`.
5. Print a sprint status: done, in review, waiting for the Tech Lead (high risk), blocked, token spend vs cap.
   End with: "Run `/sprint-review <n>` to write the sprint review for the Tech Lead."
