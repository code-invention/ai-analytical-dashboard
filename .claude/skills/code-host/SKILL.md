---
name: code-host
description: Tool-agnostic branch, pull request and review operations for GitHub, Azure Repos or GitLab. Use whenever an agent opens, updates, reviews or merges a PR.
---
# Code host (neutral interface)
Read `tools.code_host` from `project/project.yaml`.

| Operation | GitHub | Azure Repos |
| --- | --- | --- |
| open PR | `gh pr create --title "<KEY>: <summary>" --body-file <file> --base development --label risk:<level>` | `az repos pr create --title ... --description ... --target-branch development` |
| add label | `gh pr edit <n> --add-label risk:high` | add the `risk:high` tag on the PR in the web UI (no `az` flag) |
| review comment | `gh pr review <n> --comment -b "<text>"` / `--request-changes` / `--approve` | `az repos pr set-vote --vote approve/reject` + thread comment |
| status checks | `gh pr checks <n>` | `az repos pr policy list --id <n>` |
| approvals | `gh pr view <n> --json reviews --jq '.reviews[] \| select(.state=="APPROVED") \| .author.login'` | `az repos pr reviewer list --id <n>` |
| merge (only after the up-to-date check below) | `gh pr merge <n> --squash --delete-branch` | `az repos pr update --id <n> --status completed --squash true` |
| view PR | `gh pr view <n> --json state,baseRefName,headRefName,title,labels,body,headRefOid` | `az repos pr show --id <n>` |
| read review (summary) | `gh api graphql -F o=<owner> -F r=<repo> -F n=<n> -f query='query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){comments(last:100){nodes{createdAt body author{login __typename}}}}}}' --jq '[.data.repository.pullRequest.comments.nodes[] \| select(.author.__typename == "Bot" and .author.login == "claude" and (.body \| startswith("## Code review")))] \| last // empty'` (the reviewer is the Claude GitHub App: type `Bot`, login `claude`) | Pull Request Threads REST API (`GET …/pullRequests/<n>/threads`) |
| read review (inline, unresolved) | `gh api graphql -F o=<owner> -F r=<repo> -F n=<n> -f query='query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){reviewThreads(first:100){pageInfo{hasNextPage} nodes{id isResolved isOutdated path line originalLine comments(first:20){nodes{databaseId createdAt author{login __typename} body}}}}}}}'`; keep `isResolved == false`. If `pageInfo.hasNextPage` is true, escalate (more than 100 threads). Outdated threads have `line: null`: use `originalLine` | same thread list, status `active` |
| read Tech Lead comments | the summary query above; keep `author.__typename == "User"` and `author.login == <tech_lead_account>`, skip bodies starting with `## Review fixes` or `[fix-review]` (posted by /fix-review with the same login), and keep only those created after the latest `## Review fixes` summary | thread list, filter on author |
| reply to inline comment | `gh api repos/<owner>/<repo>/pulls/<n>/comments/<databaseId of the thread's first comment>/replies -f body="[fix-review] <text>"` (GitHub only accepts replies to the top-level comment, `comments.nodes[0]`) | reply in the thread in the web UI |
| check out PR branch | `git fetch origin <branch>`; if `.worktrees/<branch>` is missing: `git worktree add -B <branch> .worktrees/<branch> origin/<branch>`, otherwise `git -C .worktrees/<branch> merge --ff-only origin/<branch>`; then `git -C .worktrees/<branch> rev-parse HEAD` must equal `headRefOid` | same git commands |
| wait for checks | `gh pr checks <n> --watch --interval 30` | `az repos pr policy list --id <n>` until no policy is queued or running |
| resolve a thread | `gh api graphql -f query='mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}' -F t=<thread id>` | set the thread status to resolved in the web UI |
| request a new review | `gh pr edit <n> --remove-label claude-review` (ignore "label not found"), then `gh pr edit <n> --add-label claude-review`. A push alone starts no review. Note the time of the add, and record the `headRefOid` that you read just before it (the reviewed SHA of the merge checklist). On a branch that changes `.github/workflows/`, add the label only after "view PR" shows `headRefOid` equal to the fix commit (the Tech Lead pushes it, ADR-014); otherwise the review runs on the old head | not used (no Claude review workflow) |
| summary comment | `gh pr comment <n> --body-file <file>` | thread comment |

In the table, `\|` is only markdown escaping: type a plain `|` when running the command.
`gh api`, `git fetch` and `git push` are not pre-approved in `.claude/settings.json` (`gh api` can also delete), so each call asks for approval unless the session runs in auto mode. Widening that list is a Tech Lead decision.

PR body template:
```
## What
## Why (link to work item, requirement IDs)
## Evidence
<lint and test commands and their results, from .claude/verify.log; the brief's "Done when" check and its output>
## Risk
risk:<low|medium|high> — <why>; every risk label merges only after the merge checklist (ADR-014)
## Screenshots (UI)
## Checklist
- [ ] Tests added  - [ ] Docs updated  - [ ] No secrets  - [ ] SBOM/licence check green
```
Never merge with failing checks or without an APPROVE from the code-reviewer.
Never squash-merge a PR that is behind `development` (AIAD-285). Before the merge: `git fetch origin development <branch>`, read `headRefOid` (view PR), then `git merge-base --is-ancestor origin/development <headRefOid>` must succeed, and `gh pr checks <n>` must be green for that `headRefOid`. Read `headRefOid` again just before `gh pr checks` and just before the merge: it must not have changed. If not, merge `origin/development` into the PR branch (a merge commit, no rebase, no force-push), push, wait for CI, and check again. The setting "Require branches to be up to date before merging" is not available on this repository (private, GitHub Free), so this rule replaces it.
Exception, the merge train (AIAD-293, `/sprint` step 4): PRs of one train may merge behind `development` in the train order when all of these hold: CI is green on the train head and on every PR head, every PR head is unchanged since the train was built (merge with `--match-head-commit`), and every commit on `origin/development` after the train base is the squash merge of an earlier PR of this train. Before each merge, `origin/development` has the tree of the train commit of the PR before, and `git merge-tree --write-tree origin/development <head SHA>` gives the tree of the train commit of this PR. After each merge, `git diff --quiet origin/development <train commit of that PR>` must succeed. Otherwise stop before the next merge and tell the Tech Lead (`/sprint` step 4). Never merge the train PR itself.
**Merge checklist (ADR-014, amended 2026-12-02 by AIAD-294).** The Orchestrator merges a PR of every risk label, `risk:high` included, only when all of these hold. On GitHub Free the agents and the Tech Lead share one account, so the "approvals" check gives no result: this checklist is the approval.
1. **APPROVE on the reviewed SHA.** The verdict is APPROVE in the latest `## Code review` comment from the "read review (summary)" query. All of these hold:
   - The comment is created after the last `claude-review` label event (`gh api repos/<owner>/<repo>/issues/<n>/events`, event `labeled`, label `claude-review`).
   - The **reviewed SHA** is the `headRefOid` that you read just before you added that label.
   - The comment comes from the `review` job, not from a mention run: no PR comment or review comment that contains `@claude` is created after that label event.
2. **Only tracker changes after APPROVE.** Compute the expected tree `T=$(git merge-tree --write-tree <reviewed SHA> origin/development)`. `git diff --name-only $T <headRefOid>` lists only files in `docs/backlog/items/`. If `git merge-tree` reports a conflict, or the diff lists other files, the PR needs a new review.
3. **Close step done.** `origin/development` is merged into the branch (a merge commit, never a rebase or force-push). The `done` move and `promote` are the last tracker commit. In a merge train, `promote` runs once on the train and is committed on the last PR branch (`/sprint` step 4); every other PR of the train needs only its `done` move.
4. **Up to date and green.** The AIAD-285 check above passes (or the merge train checks, AIAD-293). Merge with `gh pr merge <n> --squash --match-head-commit <headRefOid>`.
5. **Done when met.** The brief's "Done when" items and the acceptance checks are met, with evidence in the tests or the review.
6. **No open Tech Lead check.** A `Tech Lead check:` line in any `## Code review` on the PR stays open until the Tech Lead answers it. The answer is a comment that starts with `Tech Lead:`, from the "read Tech Lead comments" query, created after that review. A later review without the line does not close the check. Agents never post a comment that starts with `Tech Lead:`.
A PR always needs a `Tech Lead check:` and the Tech Lead's answer when it changes `.github/workflows/`, `deploy/`, `scripts/`, a Dockerfile, `.claude/`, `CLAUDE.md`, `.mcp.json`, `project/decisions/`, `project/project.yaml`, `project/project.schema.json` or `docs/ai-usage-policy.md` (ADR-010, ADR-014). If the reviewer did not add the line, the Orchestrator asks the Tech Lead. If the agent token cannot merge a PR that changes `.github/workflows/`, the Tech Lead merges it.
**After the merge** (a duty, not a precondition): confirm that the Dev deploy of the merge succeeded. If it failed, tell the Tech Lead and open a fix task.
The `risk:low|medium|high` labels are created once by `/setup-project` (`gh label create risk:high --color B60205` etc.).
Task PRs target `development`. Release PRs `development` → `main` are opened by the Orchestrator and merged only by the Tech Lead.
