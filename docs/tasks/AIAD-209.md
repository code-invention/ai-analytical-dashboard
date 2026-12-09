# AIAD-209: Email IT Operations on failed sync runs, at most once per connector per hour

**Story:** AIAD-75 · **Requirement IDs:** REQ-063 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Data migration (new revision `alert_log`) on tenant-scoped data with row-level security. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-138
**Branch:** `feat/AIAD-209-failed-sync-alerts` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The worker sends an email through the EU mail service (`SMTP_*`, `ALERT_EMAIL_*`) when a sync run fails, with tenant, source and error class and no record content, and records it in `app.alert_log`.

## Context
- Files to change or add:
  - `backend/src/aiad/sync/alerts.py`
  - `backend/migrations/versions/<NNNN>_alert_log.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/tests/sync/test_alerts.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-063`).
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
- [ ] Given three failures of one connector within an hour, when they end, then one email is sent (REQ-063).
- [ ] Given the email, when read, then it holds tenant, source and error class only.
- [ ] Tests: Integration tests with a fake SMTP server; names contain REQ-063. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-063")`, or `REQ-063` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_alerts.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-209 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
