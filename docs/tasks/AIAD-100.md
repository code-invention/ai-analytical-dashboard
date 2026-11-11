# AIAD-100: External: prepare Dev and Staging on the shared VM (folders, deploy users, keys, DNS, TLS, allow-list)

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-068, REQ-070 · **Labels:** devops · **Estimate:** M · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Infrastructure and production-like configuration on the shared VM.
**Depends on:** none
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
IT Operations prepares the host side of Dev and Staging before Sprint 1 (Gate 2 decision 3, OQ-41), so that the Sprint 1 deploy tasks can deploy.

## Context
- Files to change or add:
  - VM: `/opt/stacks/aiad-dev/`, `/opt/stacks/aiad-staging/` (mode 700, owner the deploy user)
  - GitHub repository secrets: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`, `### REQ-068`, `### REQ-070`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] Deploy users `deploy-dev` and `deploy-staging` exist with `restrict,command=` keys, `AllowUsers`, no password, no PTY or forwarding, fail2ban (OQ-42).
- [ ] DNS and Let's Encrypt certificates for aiad-dev.code-invention.com and aiad-staging.code-invention.com work through nginx-proxy.
- [ ] The proxy IP allow-list admits only the office network and the company VPN for Dev and Staging (REQ-068).
- [ ] The four repository secrets exist (names from architecture §12); no value is in the repository.
- [ ] Moved to AIAD-112 (2026-11-11): after the compose task is merged, IT Operations fills `.env` (mode 600) and installs `deploy/deploy.sh` root-owned in `/usr/local/bin` as the forced command.
- [ ] Confirmation: IT Operations confirms in writing (comment on this item or e-mail to the Tech Lead), including that the interim forced command accepts only `deploy <40-hex SHA>`. The earlier `ssh … --help` check does not apply: the forced command rejects every other input, and agents hold no deploy key.
