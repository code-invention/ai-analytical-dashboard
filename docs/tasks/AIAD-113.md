# AIAD-113: Walking skeleton: browser → web → api → db on Dev, with nginx proxy rules and security headers

**Story:** AIAD-74 · **Requirement IDs:** REQ-062, REQ-068, REQ-035 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Production web config: `nginx.conf` (CSP, HSTS, `frame-ancestors`, body limit) ships in the image that runs on Production, and `/api/ping` is open before auth exists. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-111, AIAD-112, AIAD-114
**Branch:** `feat/AIAD-113-walking-skeleton-dev` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
One end-to-end path works on Dev: the SPA loads from `web`, calls `/health` and a `GET /api/ping` that runs `SELECT 1` without a tenant context and reads no tenant data, and the page shows the result; `web` proxies `/api/*` and `/health`, passes SSE through and sets the security headers.

## Context
- Files to change or add:
  - `frontend/nginx.conf` (proxy `/api/` and `/health` to `api:8000`; `proxy_buffering off` and `X-Accel-Buffering: no` for `text/event-stream`; 300 s read timeout; 25 MB body)
  - Security headers: CSP without `unsafe-inline` scripts, HSTS, `X-Content-Type-Options`, `frame-ancestors 'none'`, `Referrer-Policy`
  - `backend/src/aiad/main.py` (`GET /api/ping`, removed again when the auth task lands)
  - `frontend/e2e/skeleton.spec.ts`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-062`, `### REQ-068`, `### REQ-035`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No auth yet; `/api/ping` returns no data except `{"db":"ok"}`. It runs `SELECT 1` only: no tenant context, no table read. AIAD-122 removes it. If AIAD-122 has already merged, do not add `/api/ping`; the page calls `/health` only.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [x] Given the Dev URL from the office network, when the page loads, then it shows "db ok". (Tech Lead, 2026-11-16)
- [x] Given any response from `web`, when headers are checked, then the security headers are present.
- [x] Given `GET /api/ping`, when it runs, then the response is exactly `{"db":"ok"}` and the handler runs `SELECT 1` and reads no table (unit test).
- [x] Given the deploy-dev run of this PR, when it ends, then the JSON summary shows `"health":"ok"`. (Run 43894836977 at 33fea64: all steps ok, `"status":"ok"`.)
- [x] Tests: Playwright `skeleton.spec.ts` against the local Compose stack; header assertions; test names contain REQ-062 and REQ-068. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-062")`, or `REQ-062` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [x] End-to-end check (with a local override that publishes `web`; CI job: AIAD-242): `docker compose -f deploy/compose.yaml --env-file deploy/.env.example up -d && cd frontend && npx playwright test e2e/skeleton.spec.ts`
- [x] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [x] Item AIAD-113 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
