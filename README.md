# AI Powered Analytical Dashboard (AIAD)

AIAD is an internal web app for Code Invention and EW-Tec. It syncs data from MOCO, Jira, TeamOS (Notion) and HubSpot into one Postgres data model. It shows the data as dashboards, and an AI chat answers questions from approved metric definitions.

- **Client:** Code Invention (internal)
- **Tech Lead:** Orges Avdiu
- **Requirements:** [docs/prd.md](docs/prd.md)
- **Project settings:** [project/project.yaml](project/project.yaml)
- **Team rules:** [CLAUDE.md](CLAUDE.md)

## Environments

| Environment | URL | Deploys |
| --- | --- | --- |
| Dev | https://aiad-dev.code-invention.com | On every merge to `development` |
| Staging | https://aiad-staging.code-invention.com | Daily from `main` |
| Production | https://aiad.code-invention.com | Manual, after Gate 4 (including the Team Lead's go-live approval) and the Tech Lead's approval (`deploy-prod`) |

Dev and Staging are reachable only from the office network and the company VPN.

## Commands

| Command | Use |
| --- | --- |
| `/kickoff` | Start delivery from the PRD and prepare Gate 1. |
| `/sprint` | Run a build sprint. |
| `/status` | Show the phase, gates, work items, environments and token spend. |
