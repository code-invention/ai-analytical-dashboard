---
status: accepted   # proposed | accepted | superseded
date: 2026-11-11
decided_by: Orges Avdiu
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
- **Effect on the actor guard (ADR-010).** The guard still checks for `orges-ci`. Agents cannot dispatch workflows or edit workflow YAML. They cannot start `deploy-prod.yml`, because `workflow_dispatch` needs Actions write. They cannot push changes to `.github/workflows/`, because that needs the Workflows permission. The Tech Lead pushes workflow changes with the full login after review. Agents can still trigger workflows indirectly and change the repository files that workflows run (see Residual risk).
- **Write access** to the repository stays limited to the Tech Lead (ADR-010).

## Rule edits after acceptance
These edits apply only **after** this ADR is `accepted`. Each one goes in its own PR. Until then, `CLAUDE.md`, the skills, `/sprint` and ADR-010 stay as they are, and Gate 3 decision 8 applies.

| File | Edit |
| --- | --- |
| `CLAUDE.md`, section Risk | A `risk:high` PR merges only after the Tech Lead approves it on the code host. On GitHub Free (ADR-014), the approval is the Tech Lead's own merge; agents never merge a `risk:high` PR. |
| `.claude/skills/code-host/SKILL.md` | The "approvals" check does not apply under ADR-014. The merge rule for `risk:high` is: only the Tech Lead merges. |
| `.claude/commands/sprint.md` | A `risk:high` PR waits for the Tech Lead's merge. The Orchestrator does not merge it and does not mark it approved. |
| ADR-010, OQ-30 A and process controls | Replace "a dedicated GitHub bot account for agents" with "restricted agent credentials per ADR-014". Replace "write access only for the Tech Lead and the bot account" with "write access only for the Tech Lead". |

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Merge by the Tech Lead + restricted agent token (chosen)** | No new account; matches the current practice; agents cannot dispatch workflows or edit workflow YAML | No GitHub approval record; the approval cannot be verified in GitHub; an agent with Contents and Pull requests write can technically merge |
| A1: approval comment (`Tech Lead approval:`) + merge (earlier draft) | A visible text record on the PR | The comment comes from the same account as the agents, so it proves nothing more than the merge; it adds a step without adding assurance (PR #6 review) |
| B1: bot (machine) account for agents (ADR-010 plan) | Real GitHub approvals; separate identities | A second account with a mailbox, 2FA and a token to manage; the Tech Lead decided against it |
| B2: a workflow opens agent PRs as `github-actions[bot]` | The PR author is not `orges-ci`, so the Tech Lead can post a real GitHub approval; no new account | Needs the repository setting "Allow GitHub Actions to create and approve pull requests", which also lets any workflow approve PRs; PRs opened with `GITHUB_TOKEN` do not trigger CI without a workaround; the workflow itself becomes a `risk:high` change |
| B3: organisation GitHub App for agents | No password; tokens expire after 1 hour; narrowest permissions | Needs a script to create tokens; a private key on the agent machine |
| No separate token (agents keep the full `orges-ci` login) | No setup | Agents can start `deploy-prod.yml` and change workflows; the actor guard has no effect |

## Consequences
- The GitHub "approvals" check in the `code-host` skill gives no result on this project. The merge by the Tech Lead replaces it, after the rule edits above.
- **Residual risk (accepted by the Tech Lead, Gate 3 decision 8, and with this ADR).** The rules forbid each path below. Each path has a named control, or the ADR states that none exists.
  - **Merge of a `risk:high` PR by an agent.** An agent with the restricted token can technically merge a `risk:high` PR. There is no detective control: every actor is `orges-ci`, so neither the merge record nor the history can tell an agent merge from a Tech Lead merge. The only control is the rule that only the Tech Lead merges `risk:high` PRs.
  - **Direct push to `development` or `main`.** Contents write lets an agent push to both branches, because GitHub Free has no branch protection. There is no detective control for the same reason.
  - **Push to `development` starts the Dev workflow.** `deploy-dev.yml` runs repository code from the pushed SHA: `npm ci --prefix scripts`, `scripts/project-config.mjs`, the Dockerfile builds and `scripts/health-check.sh`. Contents write lets an agent change all of them. Control: the Tech Lead reviews every change to `scripts/`, `deploy/` and the Dockerfiles by hand. These changes are `risk:high`.
  - **`@claude` comments start the mention job.** Any PR or issue comment with `@claude` runs the mention job in `claude.yml`, which has `pull-requests`, `issues` and `id-token` write. Control: changes to `claude.yml` need the Workflows permission, which agents do not have; the job permissions stay as reviewed.
  - **Production workflow and repository scripts.** A Production workflow that runs repository scripts from the deployed SHA would run code that agents can change. Control: the Production workflow must not run repository scripts from the deployed SHA (requirement on AIAD-214). The server-side forced command (ADR-010, ADR-011) runs only the reviewed deploy script on the VM.
  - **Forged Gate 4 file.** An agent can push `project/decisions/gate-4.md` with `status: approved` to `main`, and that file is a precondition of the Production workflow. There is no detective control. What limits it: only the Tech Lead dispatches the Production workflow (agents have no Actions write), so a forged file alone starts nothing; and the server-side forced command limits a run to "deploy an image tag from ghcr.io" (ADR-010).
- Agents cannot re-run failed workflows (Actions read only). The Tech Lead re-runs them.
- Devops tasks that change `.github/workflows/` (for example AIAD-104, AIAD-106, AIAD-111 and AIAD-214) need the Tech Lead to push those commits.
- AIAD-99 is: create the restricted agent token and set it up in the agent environment.
- AIAD-214 (`deploy-prod.yml`) depends on AIAD-99.
- If the project moves to GitHub Team, or chooses B1, B2 or B3 later, a new ADR supersedes this one.
