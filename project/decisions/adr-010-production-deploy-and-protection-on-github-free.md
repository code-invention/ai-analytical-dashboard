---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended_by: ADR-014 (2026-11-11; amendment 2026-12-03, AIAD-306)
---
# ADR-010: Manual production deploy with an actor guard on the shared VM (GitHub Free)

## Context
The GitHub organisation is on the Free plan. Private repositories therefore have no branch protection, no enforced CODEOWNERS, no required reviewers, and no environments, environment secrets or environment protection rules. PRD section 7 proposes `deploy.yml`, which deploys Production on every push to `main`. `CLAUDE.md` requires the gated `deploy-prod` workflow after Gate 4 and Tech Lead approval. Requirements served: REQ-064, REQ-068, REQ-084. Open questions: OQ-30, OQ-40.

## Decision
- **OQ-40: manual only.** `deploy-prod.yml` runs only on `workflow_dispatch` with a commit SHA input. Pushes to `main` build images and deploy Staging only (by schedule, ADR-011). No workflow deploys Production on push.
- **OQ-30 A: actor guard.** The first job fails unless `github.actor` and `github.triggering_actor` are both `orges-ci`, the ref is `main`, `project/decisions/gate-4.md` has `status: approved`, and the SHA is on `main`. The deploy job runs only if the guard job passes. The guard separates the Tech Lead from agents only after OQ-31 exists: restricted agent credentials per ADR-014 (no Actions write, no Workflows permission, and no other `orges-ci` credential that agents can reach). OQ-31 is a precondition before the production workflow is enabled.
- **OQ-30: shared VM (Tech Lead decision at Gate 2, 2026-11-10, decision 1).** Production runs on the existing VM with its own deploy user and key, its own Compose project and a fixed memory reservation. IT Operations reviews memory after the first Sprint 1 backfill. If memory is tight, Production moves to its own VM before go-live.
- **Server-side controls (PRD):** each environment's key runs only the reviewed deploy script, installed root-owned in `/usr/local/bin` by IT Operations. For Dev and Staging the script accepts only `deploy <40-hex SHA>`, sets `IMAGE_TAG`, pulls that tag, runs migrations and `up -d` (IT Operations contract of 2026-11-11, AIAD-100). For Production the script accepts only `deploy <sha> <web-digest> <api-digest>`, pulls by digest and runs migrations and `up -d`; `deploy <sha>` alone exits 2 (ADR-014 residual risk "Registry overwrite", AIAD-214, AIAD-216). IT Operations owns `compose.yaml`, `compose.prod.yaml` and `.env` on the VM; the repository cannot change them.
- **Process controls:** write access is limited to the Tech Lead's account `orges-ci`; agents use that write access through the restricted token of ADR-014 (see its residual risk); the Tech Lead reviews every change to `.github/workflows/`, `deploy/` and `Dockerfile` by hand *(changed on 2026-12-03 by the ADR-014 amendment, AIAD-306: this review happens after the merge, at the latest in the sprint review)*; release PRs into `main` only by the Tech Lead.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Free plan + actor guard + server-side controls on the shared VM (chosen)** | No cost; fits the Tech Lead's GitHub Free decision; uses the VM IT Ops provides | Guards are in workflow code that anyone with write access can change; residual risk is accepted |
| GitHub Team (≈ USD 4 per user per month) | Enforced branch protection, required reviewers, environment secrets and reviewers | Not the current plan; outside this project's decisions |
| Same + separate Production VM | Smaller blast radius; frees 6 GB on the shared VM | €15–40 per month if rented; second host to patch |
| Auto-deploy on push to `main` (PRD `deploy.yml`) | Simplest pipeline | Every merge into `main` reaches Production before Gate 4; nothing enforces review on Free |

## Consequences
- **Residual risk:** a person or token with write access can change the guard or push to `main`, and can read `AIAD_DEPLOY_KEY_PROD` from a workflow. The server-side forced command limits the damage to "deploy an image from ghcr.io" (by digest in Production). The restricted agent token gets the narrowest scope (no Workflows permission, ADR-014).
- `deploy-prod.yml` keeps its `environment: production` line for documentation, but GitHub does not enforce it on Free.
- **Shared host:** a compromised or overloaded Dev or Staging container runs on the same host as Production. Per-environment users, networks, memory limits and forced-command keys reduce this; the residual risk is accepted.
- The Team Lead's go-live approval stays part of Gate 4 (REQ-064).
