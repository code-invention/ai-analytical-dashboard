# AIAD-108: Create deploy/compose.yaml and deploy/.env.example from architecture §12 (Gate 2 decision 10)

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-070, REQ-068, REQ-062 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Infrastructure and environment configuration for all three environments. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-104, AIAD-105
**Branch:** `feat/AIAD-108-compose-and-env-example` off `development`
**ADRs:** ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
IT Operations gets one Compose file for every environment and a names-only `.env.example`, so that each environment is its own Compose project with its own database, volumes, networks and limits.

## Context
- Files to change or add:
  - `deploy/compose.yaml`: services `web`, `api`, `worker`, `db` (postgres 16 + pgvector image pinned by digest), `migrate` (one-off `api` image, profile `migrate`, owner role); networks `proxy` (external, IT Ops), `app` (internal: true; web and api only), `internal` (internal: true; api, worker, db), `egress` (api, worker); volumes `db-data`, `uploads`
  - `deploy/.env.example`: every name from architecture §12 (Compose level, database, api, AI provider, worker), names only, `# secret` comments on S rows
  - `deploy/README.md`: how IT Ops copies the files and sets limits per environment
- Interfaces to use or respect:
  - Env names exactly as in architecture §12; images `ghcr.io/code-invention/ai-analytical-dashboard/{web,api}:${IMAGE_TAG}` (`IMAGE_TAG` is set by the forced command, IT Operations contract of 2026-11-11 (AIAD-100)). `web` joins the external network `proxy`, which has `name: edge` on the VM (AIAD-100), sets `VIRTUAL_HOST` and `LETSENCRYPT_HOST` from `.env`, listens on port 80, and publishes no ports.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`, `### REQ-070`, `### REQ-068`, `### REQ-062`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No service publishes a port.
- Every service has `restart: unless-stopped`, CPU and memory limits from env vars with the architecture §7 starting values, json-file logging 5 × 20 MB.
- `db` is only on `internal`.
- No secret value, no `latest` tag.
- The worker runs the same `api` image with another command.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The CI compose check (next task).
- The deploy script.

## Done when
- [ ] Given `docker compose --env-file deploy/.env.example -f deploy/compose.yaml config`, when it runs, then it succeeds.
- [ ] Given the file, when a reviewer reads it, then only `web` and `api` share the `app` network and `db` has no route to `proxy` or `egress`.
- [ ] Given `.env.example`, when compared with architecture §12, then every name is present and no value is filled for a secret.
- [ ] Tests: Covered by the compose check task; here `docker compose config` in CI. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-084")`, or `REQ-084` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `docker compose --env-file deploy/.env.example -f deploy/compose.yaml config -q`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-108 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
