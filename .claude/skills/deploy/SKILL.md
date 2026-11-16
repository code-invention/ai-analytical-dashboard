---
name: deploy
description: Tool-agnostic deployment to Dev and Staging (dedicated VM over an SSH forced command, Portainer, or client Azure/AWS). Use when checking or triggering a non-production deploy. Never deploys production.
---
# Deploy (neutral interface)
Read `environments` from `project/project.yaml`.

- Dedicated (`host: dedicated`, ADR-011): `deploy-dev.yml` and `promote-staging.yml` build the images, push them to ghcr.io and run `ssh deploy-<env>@$AIAD_HOST "deploy <sha>"` (forced command `deploy/deploy.sh`). Dev deploys on every merge to `development`. Staging deploys `main` on weekdays at 05:00 UTC; agents can trigger it early with `gh workflow run promote-staging.yml`, or with `-f rebuild=true` after a digest mismatch. Dev and Staging are VPN-only: verify with the JSON summary in the run (`status`, `health`, `images`), not with a URL call.
- Portainer: deployments run in CI by calling the stack webhook stored in secret `PORTAINER_<ENV>_WEBHOOK` after pushing the image to the registry. Dev deploys on every merge to `development` (`deploy-dev.yml`). Staging deploys `main` daily (`promote-staging.yml`); agents can trigger it early with `gh workflow run promote-staging.yml`.
- Azure / AWS: use the workflow in `.github/workflows/` that the devops-engineer created for that host; IaC lives in `infra/`.
- Verify after deploy (Portainer, Azure, AWS): call `<env url>/health` and report the version.
- Production: refuse. Tell the Orchestrator that Gate 4 approval and the `deploy-prod` workflow (with required reviewers) are needed.
