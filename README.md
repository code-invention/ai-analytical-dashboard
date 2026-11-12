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

## Frontend

`frontend/` is a Vite + React + TypeScript app (Node 22). Run these in `frontend/`:

| Command | Use |
| --- | --- |
| `npm ci` | Install the locked dependencies. |
| `npm run dev` | Start the dev server. |
| `npm run lint` | ESLint and `tsc --noEmit`. |
| `npm test` | Vitest with the 80% coverage gate. |
| `npx playwright install chromium firefox` | Install the browsers once. |
| `npm run e2e` | Playwright tests on Chromium and Firefox, with axe checks. |

## Backend tests

`backend/` uses uv. Run `uv sync`, then `uv run pytest` in `backend/`. The integration tests need PostgreSQL 16 in `AIAD_TEST_DATABASE_URL`; they skip without it.

The psycopg async integration tests do not run on native Windows, because psycopg async needs the selector event loop and Windows uses `ProactorEventLoop`. Run them in Docker or on Linux (WSL2).

## CI

`.github/workflows/ci.yml` runs on every PR: `validate-project`, `backend` (ruff, mypy, pytest with PostgreSQL 16 + pgvector, coverage >= 80%), `frontend` (lint, Vitest, Playwright), `audit` (`npm audit` and `pip-audit`), `secret-scan` (gitleaks) and `sbom`.

## Commands

| Command | Use |
| --- | --- |
| `/kickoff` | Start delivery from the PRD and prepare Gate 1. |
| `/sprint` | Run a build sprint. |
| `/status` | Show the phase, gates, work items, environments and token spend. |
