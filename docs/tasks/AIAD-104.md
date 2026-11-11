# AIAD-104: Scaffold the Python backend package and GET /health

**Story:** AIAD-74 · **Requirement IDs:** REQ-062 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Adds the Dockerfile for the image that runs on Production; ADR-010 requires the Tech Lead to review Dockerfile changes by hand (PR #6 review).
**Depends on:** none
**Branch:** `chore/AIAD-104-backend-scaffold-health` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`)

## Goal
The repository has a runnable FastAPI app in the package `aiad` with `GET /health` (200 when `SELECT 1` succeeds within 2 s, else 503, body `{"status":"ok"}` only), plus lint, type check and tests.

## Context
- Files to change or add:
  - `backend/pyproject.toml` (uv; Python 3.12; FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, structlog; dev: pytest, pytest-asyncio, ruff, mypy, coverage)
  - `backend/src/aiad/main.py` (app factory), `backend/src/aiad/health.py`, `backend/src/aiad/config.py` (pydantic-settings, env names from architecture §12)
  - Module folders from architecture §2 ("Module layout"), empty `__init__.py` only where needed
  - `backend/Dockerfile` (multi-stage, non-root user, no dev deps)
  - `backend/tests/test_health.py`
- Interfaces to use or respect:
  - `GET /health` (docs/api/openapi.yaml)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-062`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Thin routers call services (engineering standards).
- The health body never contains versions, data or secrets (REQ-062).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Database roles and migrations (task "database roles and schemas").

## Done when
- [ ] Given the API and the database run, when `GET /health` is called, then it returns 200 and `{"status":"ok"}`.
- [ ] Given the database is down or slower than 2 s, when `GET /health` is called, then it returns 503 with the same minimal body.
- [ ] Tests: Unit tests with a fake DB probe for 200 and 503; integration test against Postgres 16. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-062")`, or `REQ-062` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run ruff check . && uv run mypy src && uv run pytest -q tests/test_health.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-104 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
