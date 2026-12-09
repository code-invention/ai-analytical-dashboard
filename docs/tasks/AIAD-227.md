# AIAD-227: Flag projects at risk: v_project_risk and the thresholds API (Jira rules)

**Story:** AIAD-44 · **Requirement IDs:** REQ-032 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Data migration (new revision `project_risk`) on tenant-scoped data with row-level security. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-152
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. The budget burn rules and the margin rule are deferred (REQ-032 partial deferral), so the dependency on AIAD-141, `app.margin_target` and the margin-target endpoint are removed. The view evaluates the Jira rules only. The deferred rules come back when the MOCO scope widens (AIAD-265).
**Branch:** `feat/AIAD-227-projects-at-risk-api` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`curated.v_project_risk` evaluates the Jira rules (> 20% overdue; sprint completion < 70%) with thresholds from `app.risk_threshold`; `GET /api/projects/at-risk` returns flags with rule texts; `GET/PUT /api/settings/risk-thresholds` (Management, OQ-19 default). Budget burn and margin rules are deferred.

## Context
- Files to change or add:
  - `backend/migrations/versions/<NNNN>_project_risk.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/src/aiad/api/risk.py`
  - `backend/tests/api/test_project_risk.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-032`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: use the next free revision; `/sprint` gives the number in the delegation message. The head on `development` is 0045 on 2026-12-09. At rebase, set `down_revision` to the current head on `development`; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given 25% overdue issues, when evaluated, then the project is flagged with the text of the overdue rule (REQ-032).
- [ ] Given a changed threshold, when the next evaluation runs, then it uses the new value.
- [ ] Tests: Integration tests; names contain REQ-032. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-032")`, or `REQ-032` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_project_risk.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-227 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
