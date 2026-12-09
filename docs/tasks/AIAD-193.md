# AIAD-193: Add server-side CSV export with formula escaping

**Story:** AIAD-37 · **Requirement IDs:** REQ-025, REQ-053 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Exports per-person records (time entries, owners) as CSV (PR #6 review). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-147
**Branch:** `feat/AIAD-193-csv-export-formula-escape` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`POST /api/query/export` returns CSV of exactly the rows and columns the user may see with the current filters; values starting with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'`.

## Context
- Files to change or add:
  - `backend/src/aiad/api/query.py` (export route), `backend/src/aiad/metrics/csv_export.py`
  - `backend/tests/metrics/test_csv_export.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-025`, `### REQ-053`).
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
- [ ] Given a cell `=HYPERLINK(...)`, when exported, then the CSV holds `'=HYPERLINK(...)` (REQ-025).
- [ ] Given an Admin-only user, when exporting, then AIAD returns 403 (REQ-053).
- [ ] Tests: Unit and integration tests; names contain REQ-025. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-025")`, or `REQ-025` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_csv_export.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-193 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
