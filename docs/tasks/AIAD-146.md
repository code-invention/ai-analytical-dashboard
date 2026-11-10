# AIAD-146: Define the versioned widget spec, its JSON Schema and the validate endpoint

**Story:** AIAD-36 · **Requirement IDs:** REQ-024, REQ-034 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-104
**Branch:** `feat/AIAD-146-widget-spec-schema` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
One Pydantic model `WidgetSpec` (`spec_version`, `type` kpi|line|bar|table, `title`, `query` {metric|dataset, dimensions, filters, time_range, compare_to, target}, `options`, `layout`) generates `docs/api/widget-spec.schema.json` and TypeScript types; `POST /api/widgets/validate` returns 422 problem details for an invalid spec.

## Context
- Files to change or add:
  - `backend/src/aiad/dashboards/spec.py`, `backend/src/aiad/api/widgets.py`
  - `docs/api/widget-spec.schema.json`
  - `frontend/src/generated/widget-spec.ts` (generated; script in `frontend/package.json`)
  - `backend/tests/dashboards/test_spec.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-024`, `### REQ-034`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The spec never contains SQL.
- A CI step fails if the generated files are stale.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an invalid spec, when it is validated or saved, then AIAD returns 422 and saves nothing (REQ-024).
- [ ] Tests: Unit tests for valid and invalid specs; names contain REQ-024. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-024")`, or `REQ-024` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/dashboards/test_spec.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-146 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
