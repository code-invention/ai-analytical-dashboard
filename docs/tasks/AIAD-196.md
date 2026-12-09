# AIAD-196: Accept CSV and XLSX uploads up to 20 MB for Management users

**Story:** AIAD-58 · **Requirement IDs:** REQ-046, REQ-069 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — User files that may hold personal data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-125, AIAD-118
**Branch:** `feat/AIAD-196-upload-csv-xlsx` off `development`
**ADRs:** ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`POST /api/uploads` (multipart) accepts CSV or XLSX up to `UPLOAD_MAX_BYTES` (20 MB), checks the type by content (XLSX through `openpyxl` read-only, no macros), stores the file in the tenant folder of the uploads volume and an `app.upload` row; the original is deleted after mapping or after 7 days unconfirmed (OQ-33).

## Context
- Files to change or add:
  - `backend/src/aiad/uploads/routes.py`, `uploads/storage.py`, `uploads/sniff.py`
  - `backend/migrations/versions/<NNNN>_upload.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/tests/uploads/test_upload.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-046`, `### REQ-069`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: use the next free revision; `/sprint` gives the number in the delegation message. The head on `development` is 0045 on 2026-12-09. At rebase, set `down_revision` to the current head on `development`; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- File content is data only; never sent to the model outside data blocks (REQ-069).
- Random storage names; no user-supplied path.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a 21 MB file or a `.exe` renamed to `.csv`, when uploaded, then AIAD rejects it with a clear message (REQ-046).
- [ ] Given an Admin-only user, when uploading, then 403.
- [ ] Given an unconfirmed upload older than 7 days, when the cleanup job runs, then the file is gone.
- [ ] Tests: Integration tests with synthetic files; names contain REQ-046. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-046")`, or `REQ-046` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/uploads/test_upload.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-196 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
