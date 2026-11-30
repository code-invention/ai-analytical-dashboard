# AIAD-186: Add the never-store scan after a full synthetic sync and the PII inventory check

**Story:** AIAD-89 · **Requirement IDs:** REQ-077, REQ-003, REQ-004, REQ-005, REQ-006, REQ-070 · **Labels:** qa · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-133, AIAD-134, AIAD-136, AIAD-153, AIAD-145, AIAD-121, AIAD-266
**Scope note (MOCO scope, Management 2026-11-30):** Extended. The full synthetic sync runs the MOCO connector with the default area config (REQ-086). The scan also checks that `raw` and `core` hold no MOCO employment, client, budget, invoice, planned billing or cost rate record, and that MOCO project and task rows hold only ID and name. This check runs on a fresh synthetic sync. Switching an area off later stops the fetch and deletes nothing, so earlier records of that area stay by design (OQ-47b, decided, Tech Lead 2026-11-30); the scan does not treat them as a failure.
**Branch:** `test/AIAD-186-never-store-scan` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
A test runs a full synthetic sync of all four connectors with payloads that contain every never-store field (IBAN, credit number, home address, birthday, absence type, salary, worklogs, TAL data, excluded pages, HubSpot contact details) and then scans `raw`, `core`, the index and the captured logs; a second test compares personal columns in the schema with the PII inventory in architecture §9.

## Context
- Files to change or add:
  - `backend/tests/compliance/test_never_store.py`, `test_pii_inventory.py`
  - `backend/tests/compliance/pii_columns.yaml` (columns tagged personal; reviewer keeps it in sync with architecture §9)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-077`, `### REQ-003`, `### REQ-004`, `### REQ-005`, `### REQ-006`, `### REQ-070`).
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
- [ ] Given the full synthetic sync, when the scan runs, then it finds 0 never-store values (REQ-077).
- [ ] Given the default MOCO area config, when the scan runs, then it finds no record of an off MOCO area (REQ-086, REQ-003).
- [ ] Given a new personal column not in the YAML list, when the inventory test runs, then it fails.
- [ ] Given the captured logs of the sync and one chat, when searched for credential values, then none is found (REQ-070).
- [ ] Tests: This task is the test; names contain REQ-077, REQ-070. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-077")`, or `REQ-077` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/compliance`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-186 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
