---
key: AIAD-107
type: task
title: Align ai-usage-policy.md and prd.md with ADR-005, 008, 009, 010 and 011
  (Gate 2 decision 13)
status: done
parent: AIAD-91
labels:
  - docs
  - risk:low
  - sprint-1
estimate: S
rank: 1040
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/15
---
## Goal
The policy and the PRD no longer conflict with the Tech Lead's Gate 2 decisions (architecture §14 items 1, 2, 3, 10, 11 and 12).

Brief: [docs/tasks/AIAD-107.md](../../tasks/AIAD-107.md) · Requirements: REQ-079, REQ-078, REQ-070, REQ-064 · Sprint: 1 · Branch: `docs/AIAD-107-align-policy-prd-adrs`

## Areas likely touched
- `docs/ai-usage-policy.md` §1 (runtime AI: standard OpenAI API, `store=false`, no DPA by Tech Lead decision; ADR-005), §2 (real data in Dev/Staging and per-task agent permission; ADR-008; `client_data_allowed: true`), §3 (app secrets in `/opt/stacks/aiad-<env>/.env`; ADR-009)
- `docs/prd.md` §7 Hosting (no auto-deploy `deploy.yml`; manual `deploy-prod.yml`, ADR-010), §7 Delivery process (GitHub Free compensating controls instead of branch protection/CODEOWNERS; ADR-010), Dev/Staging before Sprint 1 (ADR-011), per-environment deploy key names (ADR-009), Staging "every working day" (OQ-32), §7/§9 change-request wording (third tenant needs none; cuts follow §9), EU AI provider wording at lines ~262, 288, 373, 400, 416, 444

## Acceptance checks
- Given the two documents, when a reviewer reads architecture §14 items 1–3 and 10–12, then no listed conflict remains.
- Given the policy, when it names the runtime AI provider, then it matches ADR-005 and REQ-079.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (planner): backlog -> ready
- 2026-11-11: ready -> in_progress
- 2026-11-11: Policy section 4 also aligned with ADR-014 and ADR-010. Left for the Tech Lead: policy section 5 contract clause (legal template); PRD section 7 says Production moves to its own VM before the first external client, ADR-010 keeps it on the shared VM unless memory is tight
- 2026-11-11: in_progress -> in_review
- 2026-11-12: PR #15 approved (2026-11-12 09:05 UTC); minor findings 1 and 3 fixed; the Tech Lead confirms the AIAD-99 wording (finding 2)
- 2026-11-12: in_review -> done
