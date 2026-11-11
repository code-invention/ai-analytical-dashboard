---
key: AIAD-100
type: task
title: "External: prepare Dev and Staging on the shared VM (folders, deploy
  users, keys, DNS, TLS, allow-list)"
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: M
rank: 20
---
## Goal
IT Operations prepares the host side of Dev and Staging before Sprint 1 (Gate 2 decision 3, OQ-41), so that the Sprint 1 deploy tasks can deploy.

Brief: [docs/tasks/AIAD-100.md](../../tasks/AIAD-100.md) · Requirements: REQ-084, REQ-068, REQ-070 · Sprint: 0 (before Sprint 1) · Owner: IT Operations (external)

## Areas likely touched
- VM: `/opt/stacks/aiad-dev/`, `/opt/stacks/aiad-staging/` (mode 700, owner the deploy user)
- GitHub repository secrets: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS`

## Acceptance checks
- Deploy users `deploy-dev` and `deploy-staging` exist with `restrict,command=` keys, `AllowUsers`, no password, no PTY or forwarding, fail2ban (OQ-42).
- DNS and Let's Encrypt certificates for aiad-dev.code-invention.com and aiad-staging.code-invention.com work through nginx-proxy.
- The proxy IP allow-list admits only the office network and the company VPN for Dev and Staging (REQ-068).
- The four repository secrets exist (names from architecture §12); no value is in the repository.
- Moved to AIAD-112 (2026-11-11): after the compose task is merged, IT Operations fills `.env` (mode 600) and installs `deploy/deploy.sh` root-owned in `/usr/local/bin` as the forced command.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-11: IT Ops confirmed done by e-mail to the Tech Lead (2026-11-11; no PR or issue link): users deploy-dev and deploy-staging with one `restrict,command=` key each, no password, no PTY or forwarding (restrict), both in AllowUsers, fail2ban on (OQ-42); the interim forced command accepts only `deploy <40-hex SHA>`; folders mode 700, DNS and TLS for aiad-dev and aiad-staging via nginx-proxy, office and VPN allow-list with public /health, secrets AIAD_DEPLOY_KEY_DEV, AIAD_DEPLOY_KEY_STAGING, AIAD_HOST, AIAD_KNOWN_HOSTS set (names checked with gh secret list); old shared deploy user and keys removed
- 2026-11-11: backlog -> done
