# AIAD-194: Add the drill-down API that returns the records behind a widget value

**Story:** AIAD-40 · **Requirement IDs:** REQ-028 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Returns per-person records (time entries, issues, deals) behind a widget value (PR #6 review). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-147
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Invoices are not synced and revenue metrics are deferred, so the drill-down returns time entries, issues and deals only, and the dependency on AIAD-141 is removed.
**Branch:** `feat/AIAD-194-drilldown-api` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`POST /api/query/drilldown` takes a spec, the selected value and the filters, and returns the underlying records (time entries, issues, deals) from allowlisted curated detail views, with client IDs for the Client 360 link.

## Context
- Files to change or add:
  - `backend/src/aiad/metrics/drilldown.py`, `backend/src/aiad/api/query.py`
  - `backend/tests/metrics/test_drilldown.py`
  - `backend/migrations/versions/0050_v_drill.py` (Orchestrator decision 2026-12-09)
  - `curated.v_drill_time_entry`, `curated.v_drill_issue`, `curated.v_drill_deal`: record views in that migration (Orchestrator decision 2026-12-09)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-028`).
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
- [ ] Given a KPI value, when drilled down, then the returned records sum to the value with the same filters (REQ-028).
- [ ] Tests: Integration tests; names contain REQ-028. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-028")`, or `REQ-028` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_drilldown.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-194 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
