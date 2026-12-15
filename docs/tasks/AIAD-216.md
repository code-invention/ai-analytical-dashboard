# AIAD-216: External: set up Production on the shared VM before Gate 4 (deploy user, key, memory reservation, backups, alerts)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064, REQ-061, REQ-063, REQ-074, REQ-084, REQ-079 · **Labels:** devops · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Production infrastructure.
**Depends on:** none to start; AIAD-99 before the Production secrets are added (Tech Lead 2026-12-15)
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
IT Operations prepares `aiad-prod` on the shared VM (Gate 2 decision 1): own deploy user and forced-command key, fixed memory reservation, `.env`, DNS and TLS for aiad.code-invention.com, its own Entra app registration with the Production redirect URI (so the Production secret never sits in the Dev or Staging `.env`; AIAD-101, 2026-11-16), the nightly backup cron to EU storage, disk ≥ 80% and container-restart alerts, the uptime check, and the repository secrets `AIAD_DEPLOY_KEY_PROD`, `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`, `AIAD_PROD_URL`. Add these secrets only after AIAD-99 is `done` (ADR-014, amendment 2026-12-15).

## Context
- Files to change or add:
  - VM `/opt/stacks/aiad-prod/`; EU backup storage; IT Ops monitoring
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`, `### REQ-061`, `### REQ-063`, `### REQ-074`, `### REQ-084`, `### REQ-079`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] AIAD-99 (restricted agent credentials) is `done` before any Production secret is added to GitHub: `AIAD_DEPLOY_KEY_PROD`, `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`, `AIAD_PROD_URL` (Tech Lead 2026-12-15, ADR-014).
- [ ] All items above confirmed before the Gate 4 pack.
- [ ] IT Operations agrees the Production command `deploy <sha> <web-digest> <api-digest>` (Dev and Staging keep `deploy <sha>`). The `aiad-prod` forced command accepts only that digest form, and `deploy <sha>` alone fails. The `aiad-prod` Compose project uses `deploy/compose.prod.yaml`, which pulls `web` and `api` by digest (AIAD-214, ADR-014).
- [ ] The first restore test runs at go-live and then monthly, with result and duration recorded (REQ-061, REQ-074).
- [ ] Every hosting and backup endpoint is in the EU (REQ-079).
- [ ] Production has its own OpenAI EU project and service-account key; `OPENAI_BASE_URL` is the EU endpoint (ADR-005 amendment, REQ-079).
- [ ] Confirmation: IT Operations comment on this item.
