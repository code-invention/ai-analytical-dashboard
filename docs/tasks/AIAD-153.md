# AIAD-153: Sync HubSpot companies, deals, owners and deal-company links

**Story:** AIAD-18 · **Requirement IDs:** REQ-006, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Personal data (owners). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-130, AIAD-118
**Branch:** `feat/AIAD-153-hubspot-connector` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The HubSpot connector syncs companies, deals (pipeline, stage, amount, close date, owner), deal-to-company links and owners with backfill and incremental; built and tested on synthetic fixtures; the real sync starts when access exists (OQ-04).

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/hubspot/connector.py`, `hubspot/mapping.py`
  - `backend/tests/connectors/hubspot/test_hubspot.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-006`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No contacts, notes, emails or activity history; no contact detail beyond name and company (REQ-006, REQ-077).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given synthetic payloads with contacts, notes and emails, when the sync runs, then none of them is stored (REQ-006).
- [ ] Tests: Integration tests with the recorder; names contain REQ-006. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-006")`, or `REQ-006` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/hubspot`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-153 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
