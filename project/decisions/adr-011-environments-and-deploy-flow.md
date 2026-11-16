---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-011: Dev and Staging from Sprint 1, deploy flow over SSH with on-VM checks

## Context
The delivery flow deploys Dev on every merge to `development` and Staging daily from `main`; `/qa` and UAT need both. PRD section 7 adds Dev and Staging "when the team needs them" and puts Production first. `promote-staging.yml` runs Monday to Friday at 05:00 UTC; the PRD says "daily". Dev and Staging are reachable only from the office network and VPN, so GitHub-hosted runners cannot call their URLs. The template workflows use Portainer. Requirements served: REQ-041, REQ-062, REQ-064, REQ-080, REQ-084. Open questions: OQ-32, OQ-41, OQ-42.

## Decision
- **OQ-41:** IT Operations provides Dev and Staging (folders, databases, `.env`, deploy keys, subdomains, IP allow-lists) before Sprint 1. Production is set up on the shared VM before Gate 4 (ADR-010).
- **Images:** GitHub-hosted runners build `ghcr.io/code-invention/ai-analytical-dashboard/web` and `…/api`, tagged with the commit SHA and the environment name, using `GITHUB_TOKEN`.
- **Dev:** `deploy-dev.yml` on push to `development` → build → `ssh deploy-dev@AIAD_HOST <sha>`.
- **Staging (OQ-32):** `promote-staging.yml` Monday to Friday 05:00 UTC plus manual dispatch, from `main`. `main` changes only through release PRs, so weekend runs add nothing.
- **Production:** `deploy-prod.yml`, manual, guarded (ADR-010); it deploys the SHA that Staging already runs.
- **Deploy script on the VM** (forced command, one per environment): validate the SHA → `docker compose pull` → run migrations as a one-off `api` container with the owner role → `docker compose up -d` → local health check against `web` on the proxy network → evaluation run inside the environment (Dev: 10-question smoke subset; Staging and Production: full synthetic set; Staging also the management set per onboarded tenant) → print a JSON summary. The workflow fails if any step fails. This replaces the URL-based `scripts/health-check.sh` call for Dev and Staging.
- **OQ-42:** SSH from the internet for the deploy user only (details in ADR-002).
- **Amendment 2026-11-12 (Tech Lead, AIAD-110):** the local health check runs inside the `web` container (`docker compose exec web wget /health`), not on the proxy network. Reason: a check on the shared proxy network needs one more container on that network for each deploy.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **SSH forced command; checks run on the VM (chosen)** | Works with VPN-only URLs; no inbound HTTP from GitHub; the OpenAI key stays on the VM | Deploy script logic lives on the server (IT Ops copies it from `deploy/`) |
| Allow-list GitHub runner IP ranges on nginx for Dev/Staging | URL health check works unchanged | Thousands of changing ranges; opens VPN-only sites to all GitHub runners |
| Self-hosted runner on the VM | Reaches everything locally | Root-equivalent agent on a VM with real data (ADR-002) |

## Consequences
- The devops-engineer rewrites `deploy-dev.yml` and `promote-staging.yml` (Portainer steps fail for `host: dedicated`) and finishes `deploy-prod.yml`.
- The PRD wording "daily" for Staging means "every working day" (proposed PRD update).
- Evaluation runs cost OpenAI tokens on every deploy; the Dev subset keeps this small (see cost estimate).
