# AIAD-112: External: fill Dev and Staging .env from deploy/.env.example and install deploy.sh

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-084 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Secrets and environment configuration on the VM.
**Depends on:** AIAD-108, AIAD-110, AIAD-100
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
IT Operations copies `deploy/compose.yaml` to `/opt/stacks/aiad-dev` and `/opt/stacks/aiad-staging`, installs `deploy/deploy.sh` root-owned in `/usr/local/bin`, fills `.env` (mode 600), sets the forced commands and runs the Dev `api` → Staging `db` connection test.

## Context
- Files to change or add:
  - VM `/opt/stacks/aiad-<env>/`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-070`, `### REQ-084`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] `.env` mode 600, owner the deploy user (REQ-070).
- [ ] The Dev `api` container cannot connect to the Staging `db` (REQ-084).
- [ ] The forced command runs `deploy.sh` only.
- [ ] The installed `compose.yaml` and `deploy.sh` (root-owned in `/usr/local/bin`) are the repository versions, reviewed by IT Operations (AIAD-110, IT Operations contract of 2026-11-11 (AIAD-100)).
- [ ] Confirmation: IT Operations confirms with a comment; the next `deploy-dev` run prints a JSON summary.
