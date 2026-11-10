# AIAD-218: Add browser token and CSRF E2E tests and prepare the endpoint security review pack

**Story:** AIAD-80 · **Requirement IDs:** REQ-068, REQ-064, REQ-050, REQ-070 · **Labels:** qa · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-123, AIAD-113 (if webhooks ship, AIAD-200 adds its endpoint to the pack)
**Branch:** `test/AIAD-218-security-checks-review-pack` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
Playwright checks that after login no access or refresh token is in cookies (except the httpOnly session), storage or responses; a test calls every state-changing route without CSRF and expects 403; `docs/security/review-pack.md` lists TLS, headers, open ports, routes without auth, SSH set-up and the OWASP Top 10 results for IT Operations (OQ-38).

## Context
- Files to change or add:
  - `frontend/e2e/security.spec.ts`
  - `backend/tests/security/test_csrf_all_routes.py`
  - `docs/security/review-pack.md`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-068`, `### REQ-064`, `### REQ-050`, `### REQ-070`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a logged-in browser (fake IdP), when storage and responses are inspected, then no token is found (REQ-068).
- [ ] Given the pack, when IT Operations reviews it, then each OWASP item has evidence or a finding.
- [ ] Tests: This task is the test; names contain REQ-068. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-068")`, or `REQ-068` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/security.spec.ts && cd ../backend && uv run pytest -q tests/security`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-218 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
