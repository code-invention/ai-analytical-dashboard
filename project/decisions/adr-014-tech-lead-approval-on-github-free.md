---
status: proposed   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-014: Tech Lead approval of risk:high PRs without a bot account (GitHub Free)

## Context
`CLAUDE.md` says that a `risk:high` PR merges only after the Tech Lead approves it on the code host. The agents open PRs with the Tech Lead's account `orges-ci`. GitHub does not let an account approve its own PR. So no merged PR (#1 to #5) has a GitHub approval. The Tech Lead's merge was the approval. ADR-010 planned a bot account (OQ-31) for two purposes: real GitHub approvals, and an actor guard on `deploy-prod.yml` that agents cannot pass. The Tech Lead decided not to create a bot account (2026-11-10). Requirements served: REQ-064, REQ-068.

## Decision
- **Approval record.** For a `risk:high` PR, the Tech Lead posts a PR comment that starts with `Tech Lead approval:`, and then merges the PR. The comment and the merge together are the approval on the code host.
- **Only the Tech Lead merges `risk:high` PRs.** Agents never merge them. Agents never write a comment that starts with `Tech Lead approval:`.
- **Restricted agent token (replaces the bot account, OQ-31).** Agents use a fine-grained personal access token of `orges-ci`, not the Tech Lead's full login. Scope: the repository `code-invention/ai-analytical-dashboard` only. Permissions: Contents, Pull requests and Issues read and write; Actions, Checks, Commit statuses and Metadata read. Workflows: no access. Expiry: 90 days or less.
- **Effect on the actor guard (ADR-010).** The guard still checks for `orges-ci`. Agents cannot start `deploy-prod.yml`, because `workflow_dispatch` needs Actions write. Agents cannot change `.github/workflows/`, because a push to those files needs the Workflows permission. The Tech Lead pushes workflow changes with the full login after review.
- **Write access** to the repository stays limited to the Tech Lead (ADR-010).

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Comment and merge by the Tech Lead + restricted agent token (chosen)** | No new account; keeps the current practice; agents cannot start or change workflows | The approval comment is not a GitHub review; an agent with the token can technically post a forged comment |
| Bot (machine) account for agents (ADR-010 plan) | Real GitHub approvals; clear separation of identities | A second account with a mailbox, 2FA and a token to manage |
| Organisation GitHub App for agents | No password; tokens expire after 1 hour; narrowest permissions | Needs a script to create tokens; a private key on the agent machine |
| No separate token (agents keep the full `orges-ci` login) | No setup | Agents can start `deploy-prod.yml` and change workflows; the actor guard has no effect |

## Consequences
- The GitHub "approvals" check in the `code-host` skill does not work on this project. The merge rule uses the `Tech Lead approval:` comment and the Tech Lead's own merge.
- **Residual risk (accepted):** an agent with the restricted token can post a comment that looks like an approval, and can merge a `risk:high` PR. The rules forbid this, and the reviewer and the Orchestrator check it. Contents write still lets an agent push to `development` and `main`.
- Agents cannot re-run failed workflows (Actions read only). The Tech Lead re-runs them.
- Devops tasks that change `.github/workflows/` (for example AIAD-111 and AIAD-214) need the Tech Lead to push those commits.
- AIAD-99 changes from "create a bot account" to "create the restricted agent token and set it up for the agents".
- If the project moves to GitHub Team, or if a second identity is needed later, this ADR is superseded.
