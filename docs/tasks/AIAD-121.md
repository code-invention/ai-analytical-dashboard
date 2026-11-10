# AIAD-121: Add structured JSON logging with request IDs and a redaction filter

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-104
**Branch:** `feat/AIAD-121-structured-logging-redaction` off `development`
**ADRs:** ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`)

## Goal
API and worker log JSON to stdout with structlog, carry `X-Request-ID` from `web` into jobs and audit entries, and a redaction processor drops secrets, tokens, names, emails, question text and record content.

## Context
- Files to change or add:
  - `backend/src/aiad/logging.py`
  - `backend/src/aiad/main.py` (middleware)
  - `backend/tests/test_logging.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-070`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Allow-list of log fields (event, request_id, tenant_id, user_id, status, timings, error class); every other key is dropped.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a log call with `password`, `api_key`, `email` or `text` fields, when it is emitted, then the output contains none of the values (REQ-070).
- [ ] Tests: Unit tests with captured log output; names contain REQ-070, REQ-077. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-070")`, or `REQ-070` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/test_logging.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-121 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
