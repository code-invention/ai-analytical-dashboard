# Delivery metrics

Updated by `/status`, `/sprint-review` and the Orchestrator. Commands use GitHub (`gh`); `<start>` is the first day of the period.
Targets are filled in after the pilot.

## DORA delivery metrics

Definitions follow [DORA's software delivery metrics](https://dora.dev/guides/dora-metrics/). Before production exists, measure them on Staging.

| Period | Change lead time (median) | Deployment frequency (Dev / Staging / Prod) | Change fail rate | Failed deployment recovery time | Deployment rework rate |
| --- | --- | --- | --- | --- | --- |

- **Change lead time:** time from a change being committed to it being deployed (to production; to Staging until production exists). Median, hours.
  `gh pr list --state merged --base development --search "merged:>=<start>" --json number,createdAt,mergedAt`, plus the deploy run that shipped it.
- **Deployment frequency:** deployments per week.
  `gh run list --workflow promote-staging.yml --status success --created ">=<start>" --json createdAt` (likewise `deploy-dev.yml` and `deploy-prod.yml`).
- **Change fail rate:** share of deployments that need immediate intervention afterwards (rollback, hotfix or incident).
- **Failed deployment recovery time:** time from a failed deployment to service being restored.
- **Deployment rework rate:** share of deployments that were unplanned and happened because of an incident in production (hotfix releases), out of all deployments.
- **Our extra signal, rework in the backlog:** bug items and `fix:` PRs linked to work marked done in the last 30 days. Useful during build, before there are production deployments.

## PR size

| Period | Merged PRs | Median changed lines | PRs over 400 lines |
| --- | --- | --- | --- |

`gh pr list --state merged --base development --search "merged:>=<start>" --json additions,deletions` (changed lines = additions + deletions).

## Tech Lead interventions

| Date | Phase | Agent | Intervention (what the Tech Lead changed) | Reason | Tokens / $ |
| --- | --- | --- | --- | --- | --- |

## Token cost per phase and agent

Spend at API-equivalent prices (`/cost` per session); the project runs on the Claude subscription, so this is a usage guardrail, not a bill.

| Phase | Agent | Sessions | Spend ($) | Notes |
| --- | --- | --- | --- | --- |
| 1 Discovery | product-analyst (Opus) | 1 | TBD (`/cost`) | 160,411 subagent tokens, 2026-11-09 |
| 1 Discovery | orchestrator | 1 | TBD (`/cost`) | Kickoff, open-question updates for PRD commit 5c81602, gate pack |

**Total vs cap:** $X of $CAP (Y%). The Orchestrator pauses at `budget.pause_at_percent`.
