---
status: accepted   # proposed | accepted | superseded
date: 2026-11-11
accepted_by: Orges Avdiu (Tech Lead), by the merge of PR #8 (Gate 3 decision 8)
amends: ADR-010
---
# ADR-014: Tech Lead approval of risk:high PRs and restricted agent credentials without a bot account (GitHub Free)

## Context
- `CLAUDE.md` says that a `risk:high` PR merges only after the Tech Lead approves it on the code host.
- The agents open PRs with the Tech Lead's account `orges-ci`. GitHub does not let an account approve its own PR. So no merged PR (#1 to #6) has a GitHub approval. The Tech Lead's merge was the approval.
- ADR-010 planned a bot account (OQ-31) for two purposes: real GitHub approvals, and an actor guard on `deploy-prod.yml` that agents cannot pass.
- The Tech Lead decided not to create a bot account (2026-11-10).
- Gate 3 decision 8 (approved 2026-11-11) sets the interim rule: until this ADR is accepted, the Tech Lead's merge of a `risk:high` PR is the approval.
- Requirements served: REQ-064, REQ-068. Work item: AIAD-99.

This ADR amends ADR-010. It does not supersede it.

**Acceptance.** The Tech Lead accepts this ADR by merging PR #8 (Gate 3 decision 8). The Tech Lead merged PR #8 on 2026-11-11. AIAD-231 sets `status: accepted` and applies the first rule edit (ADR-010).

## Decision
- **No bot account.** The project has one GitHub identity, `orges-ci`.
- **Approval is a procedural control only.** For a `risk:high` PR, the approval on the code host is the Tech Lead's own merge of the PR. GitHub records the merge and the merging account. GitHub does not record a separate approval, and nothing in GitHub can prove that the Tech Lead, and not an agent, pressed merge. The control is the rule, not a technical check.
- **Only the Tech Lead merges `risk:high` PRs.** Agents never merge them. The Orchestrator and the code-reviewer never report a `risk:high` PR as approved before the Tech Lead merges it.
- **Restricted agent credentials (replaces the bot account of OQ-31).** Agents use a fine-grained personal access token of `orges-ci`, not the Tech Lead's full login.
  - Repository: `code-invention/ai-analytical-dashboard` only.
  - Read and write: Contents, Pull requests, Issues.
  - Read only: Actions, Checks, Commit statuses, Metadata.
  - No access: Workflows, Administration, Secrets, Environments.
  - Expiry: 90 days or less. The token lives only in the agent environment, never in the repository.
  - Setup: the `code-invention` organisation policy must allow fine-grained tokens. The policy can also require an organisation owner to approve the token (AIAD-99).
  - **Precondition: the only credential.** The restricted token is the only `orges-ci` credential that agents can reach, in the dev container and on any host where agents run. `gh auth status`, `git config --get credential.helper` and `ssh-add -l` show no other `orges-ci` credential. VS Code git-credential forwarding (`dev.containers.gitCredentialHelperConfigLocation: none`) and SSH-agent forwarding are off. Otherwise an agent can push over SSH or with the full login, and the missing Workflows permission has no effect (AIAD-99).
- **Effect on the actor guard (ADR-010).** The guard still checks for `orges-ci`. Agents cannot start workflows through `workflow_dispatch` and cannot edit workflow YAML. They cannot start `deploy-prod.yml`, because `workflow_dispatch` needs Actions write. They cannot push changes to `.github/workflows/`, because that needs the Workflows permission. Both statements hold only with the precondition above. The Tech Lead pushes workflow changes with the full login after review. Agents can still trigger workflows in other ways and change the repository files that workflows run (see Residual risk).
- **Write access** to the repository is limited to the Tech Lead's account `orges-ci` (ADR-010). Agents use that write access through the restricted token above; see Residual risk.

## Rule edits after acceptance
These edits apply only **after** the Tech Lead merges PR #8. AIAD-231 set `status: accepted` and edited ADR-010. AIAD-233 applies the other rows in one PR (Tech Lead, 2026-11-11: fewer PRs). Until each edit lands, the file it names stays as it is, and Gate 3 decision 8 applies.

| File | Edit |
| --- | --- |
| `CLAUDE.md`, section Risk | Done in AIAD-233: a `risk:high` PR merges only after the Tech Lead approves it on the code host. On GitHub Free (ADR-014), the approval is the Tech Lead's own merge; agents never merge a `risk:high` PR. |
| `.claude/skills/code-host/SKILL.md` | Done in AIAD-233: the "approvals" check does not apply under ADR-014. The merge rule for `risk:high` is: only the Tech Lead merges. |
| `.claude/commands/sprint.md` | Done in AIAD-233: a `risk:high` PR waits for the Tech Lead's merge. The Orchestrator does not merge it and does not mark it approved. A task that changes `.github/workflows/` ends with a local commit: the Orchestrator asks the Tech Lead to push the branch, then opens the PR. |
| ADR-010, OQ-30 A, process controls and residual risk | Done in AIAD-231: replace "a dedicated GitHub bot account for agents" with "restricted agent credentials per ADR-014". Replace "write access only for the Tech Lead and the bot account" with "write access is limited to the Tech Lead's account `orges-ci`; agents use that write access through the restricted token of ADR-014 (see its residual risk)". Replace "the bot token" with "the restricted agent token". |
| ADR-010, server-side controls | Done in AIAD-231: Dev and Staging keys run only the reviewed deploy script with `deploy <sha>` (IT Operations contract of 2026-11-11 (AIAD-100)); Production pulls by digest (AIAD-216). |
| `docs/architecture.md`, OQ-30 row and risk table | Done in AIAD-233: replace "the Tech Lead and the bot" with "the Tech Lead's account `orges-ci`; agents use the restricted token of ADR-014". Replace "bot token without `workflows` scope" with "restricted agent token without the Workflows permission (ADR-014)". |

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Merge by the Tech Lead + restricted agent token (chosen)** | No new account; matches the current practice; agents cannot use `workflow_dispatch` or edit workflow YAML | No GitHub approval record; the approval cannot be verified in GitHub; an agent with Contents and Pull requests write can technically merge |
| A1: approval comment (`Tech Lead approval:`) + merge (earlier draft) | A visible text record on the PR | The comment comes from the same account as the agents, so it proves nothing more than the merge; it adds a step without adding assurance (PR #6 review) |
| B1: bot (machine) account for agents (ADR-010 plan) | Real GitHub approvals; separate identities | A second account with a mailbox, 2FA and a token to manage; the Tech Lead decided against it |
| B2: a workflow opens agent PRs as `github-actions[bot]` | The PR author is not `orges-ci`, so the Tech Lead can post a real GitHub approval; no new account | Needs the repository setting "Allow GitHub Actions to create and approve pull requests", which also lets any workflow approve PRs; PRs opened with `GITHUB_TOKEN` do not trigger CI without a workaround; the workflow itself becomes a `risk:high` change |
| B3: organisation GitHub App for agents | No password; tokens expire after 1 hour; narrowest permissions | Needs a script to create tokens; a private key on the agent machine |
| No separate token (agents keep the full `orges-ci` login) | No setup | Agents can start `deploy-prod.yml` and change workflows; the actor guard has no effect |

## Consequences
- The GitHub "approvals" check in the `code-host` skill gives no result on this project. The merge by the Tech Lead replaces it, after the rule edits above.
- **Residual risk (accepted by the Tech Lead, Gate 3 decision 8, and with this ADR).** The rules forbid each path below. Each path has a named control, or the ADR states that none exists.
  - **Merge of a `risk:high` PR by an agent.** An agent with the restricted token can technically merge a `risk:high` PR. There is no detective control: every actor is `orges-ci`, so neither the merge record nor the history can tell an agent merge from a Tech Lead merge. The only control is the rule that only the Tech Lead merges `risk:high` PRs.
  - **Direct push to `development` or `main`.** Contents write lets an agent push to both branches, because GitHub Free has no branch protection for private repositories (ADR-010). There is no detective control for the same reason.
  - **Push to `development` starts the Dev workflow.** `deploy-dev.yml` builds the Dockerfiles from the pushed SHA in a job with `packages: write`, then deploys that SHA to Dev. (Amended 2026-11-16, AIAD-111 and AIAD-238: the Dev and Staging workflows no longer run `scripts/`, and the deploy key is used only in a job with `permissions: {}` and no checkout, so build-time code cannot read it.) Contents write lets an agent change the application code and the Dockerfiles (the build context is all of `frontend/` and `backend/`). There is no preventive control: a direct push to `development` builds and deploys the changed application code and Dockerfiles, can overwrite ghcr tags (see Registry overwrite), and the running Dev containers can read the Dev `.env` secrets (ADR-009). `promote-staging.yml` builds the Dockerfiles of `main` in the same way at its next run. The only control is after the fact: the Tech Lead reviews every change to `scripts/`, `deploy/` and the Dockerfiles by hand, and these changes are `risk:high`. This review covers only changes that come through a PR.
  - **Registry overwrite.** `deploy-dev.yml` runs code from `development` in a job with `packages: write`. Dockerfile builds count as repository code, like scripts. `docker/login-action` writes the token to `~/.docker/config.json`, so `persist-credentials: false` alone does not keep the token from that code. That code can push or overwrite any ghcr tag, including `:<sha>` of a reviewed `main` commit. **Dev and Staging (accepted):** they deploy by tag. The forced command accepts only `deploy <40-hex SHA>` and Compose pulls `${IMAGE_TAG}` (IT Operations contract of 2026-11-11 (AIAD-100)). So a `development` run can replace the images that Staging pulls next. The Tech Lead accepted this on 2026-11-11 to keep the IT Operations contract as it is. A consequence: the image that Staging runs and the Tech Lead tests can differ from the image that `promote-staging` built. To detect this, the deploy summary reports the digest of each running image, and `promote-staging.yml` fails when it differs from its push output (AIAD-110, AIAD-111). `promote-staging.yml` builds its own images from the `main` checkout (it never reuses a tag that another workflow pushed) and records the digest of each image from its push output. **Production (control):** Production pulls the images by those digests, never by tag. A digest is the hash of the image content, so a later tag overwrite cannot change the image that it names. `deploy-prod.yml` sends the digests from the artifact of the `promote-staging` run for that SHA (AIAD-111, AIAD-214). The Production command with digests is agreed with IT Operations in AIAD-216 before Gate 4. Until AIAD-110, AIAD-111, AIAD-214 and AIAD-216 are done, there is no control for this path.
  - **Build cache.** A Docker layer cache that a `development` run can write (a ghcr registry cache, or a `type=gha` cache in a scope that Dev runs share) can be poisoned by Dev code. `promote-staging.yml` would then build from those layers, and the digest pinned for Production would name the poisoned image. Control: `promote-staging.yml` reads no cache that a `development` run can write. It uses a cache scope that only `main` runs write, or no cache (AIAD-111).
  - **`claude.yml` jobs (review and `@claude` mention).** The `review` job runs on every agent PR, checks out files that agents can change (`CLAUDE.md`, `.claude/`) and uses the `CLAUDE_CODE_OAUTH_TOKEN` secret. Any PR comment or review comment with `@claude` starts the `mention` job. Both jobs use `id-token: write` and no `github_token`, so `claude-code-action` acts with the Claude GitHub App installation token. The rights of that token come from the App installation, not from the job's `permissions:` block. Control: the App installation has no Workflows, no Actions write and no Administration permission (checked in AIAD-99). Changes to `claude.yml` need the Workflows permission, which agents do not have. No preventive control exists against changed agent instructions that steer a review; the Tech Lead reads the review of every `risk:high` PR before the merge.
  - **`repository_dispatch`.** Contents write lets an agent send `repository_dispatch` events. No workflow listens for that trigger today. Control: no workflow may use `repository_dispatch` without a Tech Lead review; workflow changes need the Workflows permission, which agents do not have.
  - **Production workflow and repository code.** A Production workflow that runs repository scripts or local actions (`uses: ./…`) from the deployed SHA would run code that agents can change. Control: the Production workflow runs no repository scripts and no local actions, and it checks the public URL with an inline health check (AIAD-214). The server-side forced command (ADR-010, ADR-011) runs only the reviewed deploy script on the VM. It does not limit what the image contains (see Registry overwrite).
  - **Forged Gate 4 file.** An agent can push `project/decisions/gate-4.md` with `status: approved` to `main`, and that file is a precondition of the Production workflow. There is no detective control. What limits it: only the Tech Lead dispatches the Production workflow (agents cannot use `workflow_dispatch`), so a forged file alone starts nothing.
- Agents cannot re-run failed workflows (Actions read only). The Tech Lead re-runs them.
- Tasks that change `.github/workflows/` (AIAD-106, AIAD-109, AIAD-111, AIAD-120, AIAD-187 and AIAD-214) need the Tech Lead to push those commits. Each of these briefs has the handoff constraint: the engineer commits on the branch, does not push, and tells the Orchestrator; the Tech Lead pushes the branch with the full login; the Orchestrator then opens the PR.
- AIAD-99 is: create the restricted agent token and set it up in the agent environment.
- AIAD-214 (`deploy-prod.yml`) depends on AIAD-99.
- If the project moves to GitHub Team, or chooses B1, B2 or B3 later, a new ADR supersedes this one.
