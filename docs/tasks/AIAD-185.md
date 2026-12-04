# AIAD-185: Ship the prebuilt Capacity and Delivery dashboard

**Story:** AIAD-43 · **Requirement IDs:** REQ-031, REQ-071 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Shows per-person data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-184; AIAD-313, AIAD-325 (added 2026-12-04: build the Capacity and Delivery page in the new shell and with the AIAD-325 overview layout)
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Utilization per person and per team is deferred (REQ-031 partial deferral; it needs employment target hours). The dashboard shows billable ratio and hours per person and per team and delivery health per project.
**Branch:** `feat/AIAD-185-capacity-delivery-dashboard` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
A prebuilt dashboard shows hours and billable ratio per person and per team and delivery health per project (OQ-18 default; utilization deferred).

## Context
- Files to change or add:
  - `backend/src/aiad/dashboards/prebuilt/capacity_delivery.json`
  - `frontend/src/routes/dashboards/capacity.tsx`
  - `frontend/e2e/capacity.spec.ts`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-031`, `### REQ-071`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.
- **Jira not enabled (Tech Lead, 2026-12-04).** Code Invention has no Jira token. When the Jira connector is not enabled for the tenant, the dashboard hides the delivery health widgets; it does not show "No data yet". Reuse the rule and the signal of AIAD-325 (`/api/freshness` lists only enabled connectors; the widget result names its sources). Put delivery health in its own full-width last row, so that a hidden widget leaves no gap.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given synthetic data, when opened, then the widgets render per person, team and project (REQ-031).
- [ ] Given a mocked `/api/freshness` without a `jira` entry, when the dashboard opens, then it has no delivery health widget and no "No data yet" for it (REQ-031).
- [ ] Tests: Playwright; names contain REQ-031. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-031")`, or `REQ-031` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/capacity.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-185 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
