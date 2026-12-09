# AIAD-204: Add the audit log review API with OQ-05 content rules

**Story:** AIAD-68 · **Requirement IDs:** REQ-056, REQ-055 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Access to audit content about personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-160, AIAD-125
**Branch:** `feat/AIAD-204-audit-review-api` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`)

## Goal
`GET /api/admin/audit?user=&from=&to=&tool=` returns the tenant's entries; Admins without Management get metadata only (user, time, step, tool, tokens, cost, duration, status); Management of the same tenant also gets question, SQL and result summary (OQ-05 default).

## Context
- Files to change or add:
  - `backend/src/aiad/admin/audit.py`
  - `backend/tests/admin/test_audit_review.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-056`, `### REQ-055`).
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
- [ ] Given filters, when queried, then only matching entries of my tenant return (REQ-056).
- [ ] Given an Admin without Management, when an entry is opened, then question and SQL text are absent.
- [ ] Tests: Integration tests; names contain REQ-056. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-056")`, or `REQ-056` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_audit_review.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-204 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
