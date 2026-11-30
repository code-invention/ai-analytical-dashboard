# AIAD-167: Add live lookup tools for MOCO and HubSpot

**Story:** AIAD-51 · **Requirement IDs:** REQ-039 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Live access to personal data in sources. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-166, AIAD-153, AIAD-133
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. MOCO contacts are an excluded area. `live_lookup_moco` covers time entry descriptions only (the existing `MocoConnector.live_lookup("time_entry_description", ...)`). A live lookup of MOCO contact details waits until the scope widens (AIAD-265). HubSpot is not affected.
**Branch:** `feat/AIAD-167-live-lookup-moco-hubspot` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`live_lookup_moco` (time entry descriptions only; MOCO contact details wait for the wider MOCO scope) and `live_lookup_hubspot` (contacts, notes, emails, activity) on the same framework; MOCO through the API (OQ-26 default until the MCP check says otherwise).

## Context
- Files to change or add:
  - connector `live_lookup()` in `connectors/moco` and `connectors/hubspot`
  - `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-039`).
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
- [ ] Given a MOCO or HubSpot lookup, when it ends, then nothing is stored in `raw`, `core` or `curated` (REQ-039).
- [ ] Tests: Integration tests; names contain REQ-039. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-039")`, or `REQ-039` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_live_lookup_moco_hubspot.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-167 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
