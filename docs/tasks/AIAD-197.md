# AIAD-197: Propose and confirm the column mapping of an upload with never-store warnings

**Story:** AIAD-59 · **Requirement IDs:** REQ-047, REQ-069, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-196, AIAD-144
**Branch:** `feat/AIAD-197-upload-column-mapping` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
`GET /api/uploads/{id}/mapping-proposal` asks the small model for a name and type per column from the header and 20 sample rows (inside data blocks); `PUT /api/uploads/{id}/mapping` saves the user's mapping, lets the user drop columns, warns on never-store name patterns (IBAN, birthday, address, salary), loads `core.dataset_row` and deletes the original file.

## Context
- Files to change or add:
  - `backend/src/aiad/uploads/mapping.py`
  - `backend/tests/uploads/test_mapping.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-047`, `### REQ-069`, `### REQ-077`).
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
- [ ] Given an upload, when the proposal is requested, then each column has a name and type (REQ-047).
- [ ] Given a column named "IBAN", when the proposal returns, then it carries a never-store warning (REQ-077).
- [ ] Given an upload without a confirmed mapping, when the query API or the AI looks for datasets, then it is not listed.
- [ ] Tests: Integration tests with a fake model; names contain REQ-047. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-047")`, or `REQ-047` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/uploads/test_mapping.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-197 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
