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

| Date | Phase | Agent | Intervention (what the Tech Lead changed) | Reason | Tokens |
| --- | --- | --- | --- | --- | --- |
| 2026-11-10 | 1 Discovery | product-analyst | futurebrains became a third tenant; rollout order (Code Invention first, then EW-Tec and futurebrains); legal-basis check for per-person data confirmed (OQ-22); spend recorded in tokens only | Business decisions of the Tech Lead | ≈170k (subagent) |
| 2026-11-10 | 1 Discovery | product-analyst | Answered OQ-01 (no written agreements), OQ-03, OQ-04, OQ-22 (lawful basis confirmed), OQ-43, OQ-44 (no change request, no dates); authorised PRD sections 6, 7, 9 | Business decisions of the Tech Lead | ≈201k (subagent) |

## Token usage per phase and agent

The team records spend as token counts per phase and per agent. The project runs on the Claude subscription, and no cost command is available in this setup. So the USD value is not measurable, and this file shows no USD figure. The token counts are a usage guardrail, not a bill.

| Phase | Agent | Sessions | Tokens | Notes |
| --- | --- | --- | --- | --- |
| 1 Discovery | product-analyst (Opus) | 1 | ≈102k (subagent) | First Discovery pass, 2026-11-09. An earlier record gave 160,411; the Tech Lead confirms the correct value. |
| 1 Discovery | orchestrator | 1 | ≈102k | Kickoff, open-question updates for PRD commit 5c81602, gate pack |
| 1 Discovery | product-analyst (Opus) | 1 | ≈170k (subagent) | Tenant update for the Tech Lead's decisions of 2026-11-10 |
| 1 Discovery | product-analyst (Opus) | 1 | ≈201k (subagent) | Update for the Tech Lead's answers of 2026-11-10 |

**Total:** sum of the recorded token counts per phase. Phase 1 Discovery: ≈575k tokens (product-analyst ≈473k, orchestrator ≈102k). USD is not measured. **Cap:** `budget.token_cap_usd` in `project/project.yaml` is a USD value. The team cannot measure USD in this setup, so it cannot compare spend with the cap in USD. The Orchestrator reports the token totals to the Tech Lead at each gate, and the Tech Lead decides when to pause (`budget.pause_at_percent`).
