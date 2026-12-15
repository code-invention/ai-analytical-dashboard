---
key: AIAD-216
type: task
title: "External: set up Production on the shared VM before Gate 4 (deploy user,
  key, memory reservation, backups, alerts)"
status: ready
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-3
  - external
estimate: M
rank: 3260
---
## Goal
IT Operations prepares `aiad-prod` on the shared VM (Gate 2 decision 1): own deploy user and forced-command key, fixed memory reservation, `.env`, DNS and TLS for aiad.code-invention.com, its own OpenAI EU project and key (ADR-005 amendment), its own Entra app registration with the Production redirect URI (AIAD-101), the nightly backup cron to EU storage, disk ≥ 80% and container-restart alerts, the uptime check, and the repository secrets `AIAD_DEPLOY_KEY_PROD`, `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`, `AIAD_PROD_URL`. Add these secrets only after AIAD-99 is `done` (ADR-014, amendment 2026-12-15).

Brief: [docs/tasks/AIAD-216.md](../../tasks/AIAD-216.md) · Requirements: REQ-064, REQ-061, REQ-063, REQ-074, REQ-084, REQ-079 · Sprint: 3 · Owner: IT Operations (external)

## Areas likely touched
- VM `/opt/stacks/aiad-prod/`; EU backup storage; IT Ops monitoring

## Acceptance checks
- AIAD-99 (restricted agent credentials) is `done` before any Production secret is added to GitHub: `AIAD_DEPLOY_KEY_PROD`, `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`, `AIAD_PROD_URL` (Tech Lead 2026-12-15, ADR-014).
- All items above confirmed before the Gate 4 pack.
- IT Operations agrees the Production command `deploy <sha> <web-digest> <api-digest>` (Dev and Staging keep `deploy <sha>`). The `aiad-prod` forced command accepts only that digest form, and `deploy <sha>` alone fails. The `aiad-prod` Compose project uses `deploy/compose.prod.yaml`, which pulls `web` and `api` by digest (AIAD-214, ADR-014).
- The first restore test runs at go-live and then monthly, with result and duration recorded (REQ-061, REQ-074).
- Every hosting and backup endpoint is in the EU (REQ-079).
- Production has its own OpenAI EU project and service-account key; `OPENAI_BASE_URL` is the EU endpoint (ADR-005 amendment, REQ-079).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-11: aiad-prod forced command takes digests; Compose pulls by digest (ADR-014, PR #8 review round 3)
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-16: Production also needs its own OpenAI EU project and key before Gate 4 (ADR-005 amendment, 2026-11-16).
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-15: Tech Lead 2026-12-15 (main session): nobody adds a Production secret to GitHub before AIAD-99 is done (ADR-014 amendment 2026-12-15).
