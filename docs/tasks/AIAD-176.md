# AIAD-176: Add the approvals API that applies an AI widget only after a matching user approval

**Story:** AIAD-55 · **Requirement IDs:** REQ-043, REQ-055, REQ-067 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — The only AI-triggered write path. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-175, AIAD-178, AIAD-160
**Branch:** `feat/AIAD-176-approvals-apply-widget` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
`GET /api/approvals`, `POST /api/approvals/{id}/approve|reject`; approve records `app.widget_proposal` (spec hash, status, approver), and the API (role `aiad_app`, not `aiad_ai`) writes the widget only if the approval matches the same user and spec hash; reject changes nothing; both write an audit event. Resuming the paused graph moved to AIAD-309 (planning PR #206).

## Context
- Files to change or add:
  - `backend/src/aiad/api/approvals.py`, `backend/src/aiad/dashboards/apply.py`
  - `backend/migrations/versions/0022_widget_proposal.py`
  - `backend/tests/api/test_approvals.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-043`, `### REQ-055`, `### REQ-067`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an approval by user A, when user B calls approve, then AIAD returns 403 and writes nothing (REQ-043).
- [ ] Given a spec changed after the preview, when approved, then the hash mismatch rejects it.
- [ ] Given approve or reject, when it happens, then an audit row exists (REQ-055).
- [ ] Tests: Integration tests; names contain REQ-043. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-043")`, or `REQ-043` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_approvals.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-176 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
