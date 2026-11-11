---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-002: Hosting on an own EU VM with Docker Compose, and environment isolation

## Context
PRD section 7 (IT Operations, 2026-11-09) fixes the hosting: one VM on a Code Invention dedicated server in a German data centre, Ubuntu 22.04, 4 vCPU / 16 GB / 150 GB, Docker Compose, nginx-proxy with Let's Encrypt, images on `ghcr.io`, SSH deploys with a forced-command key per environment. Dev, Staging and Production share this VM (Gate 2 decision 1). All environments hold real data. Requirements served: REQ-062, REQ-064, REQ-068, REQ-074, REQ-079, REQ-084. Open questions: OQ-42 (SSH for the deploy user).

## Decision
- One Compose project per environment in `/opt/stacks/aiad-<env>` (`aiad-dev`, `aiad-staging`, `aiad-prod`), each with its own database volume, upload volume, networks and `.env`. Services: `web`, `api`, `worker`, `db` (PostgreSQL 16 + pgvector).
- Networks per environment: `internal` (`internal: true`; `db`, `api`, `worker`), `app` (`internal: true`; `web` and `api` only; `web` forwards `/api/*` and `/health` to `api`), `egress` (`api`, `worker`; outbound HTTPS to sources and OpenAI), and the shared `proxy` network (`web` only). No service publishes a port. No network joins two environments.
- CPU and memory limits and `restart: unless-stopped` on every service. Starting limits: Production 2 vCPU / 6 GB, Staging 1 vCPU / 4 GB, Dev 1 vCPU / 4 GB (split per service in `docs/architecture.md`).
- One shared nginx-proxy + acme-companion stack (`/opt/stacks/proxy`, IT Operations). Per-host `vhost.d` files: IP allow-list (office network and VPN) for Dev and Staging; 25 MB body limit; 300 s read timeout and no buffering for `/api/chat/*`. Webhook paths are public on Staging and Production only.
- **OQ-42:** SSH stays open to the internet for the deploy user only, with `restrict,command="/opt/deploy/deploy-<env>.sh"` keys, `AllowUsers`, no password login, no forwarding, no PTY, and fail2ban. Administrators log in from the office network only. The endpoint security review (REQ-064, OQ-38) checks this.
- Production stays on the shared VM with a fixed memory reservation. It moves to its own VM only if the Sprint 1 memory review shows it is needed (ADR-010).

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Own EU VM + Compose (chosen, PRD)** | Data stays on Code Invention hardware in Germany; near-zero cash cost; simple to operate | Single host: no HA; shared resources between environments; IT Ops patches the OS |
| Azure App Service / Container Apps + Azure Database for PostgreSQL (EU) | Managed backups, scaling and TLS; environment protection | Monthly cost (≈ €150–400 for three environments); not the IT Ops decision; more IaC work for one developer |
| Self-hosted GitHub runner on the VM (named in a `project.yaml` comment) | No inbound SSH; reaches VPN-only URLs | The runner needs Docker access (root-equivalent) on a VM with real data; any workflow change runs on the VM; GitHub-hosted + SSH needs no long-running agent |

## Consequences
- Isolation tests in CI check the Compose config: no published port, limits and restart policy on every service, `db` only on `internal`, and only `web` and `api` on `app` (REQ-084).
- GitHub-hosted runners cannot reach the VPN-only Dev and Staging URLs. The deploy script on the VM runs the health check and the evaluation run locally and returns the result over SSH (see ADR-011).
- Resources are tight (14 GB of limits plus the proxy and the OS on 16 GB). IT Operations reviews the sizing after the Sprint 1 backfill.
- Ubuntu 22.04 standard support ends in April 2027. The shared VM upgrades to 24.04 before April 2027.
