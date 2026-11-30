# AIAD-167: Add live lookup tools for MOCO and HubSpot

**Story:** AIAD-51 · **Requirement IDs:** REQ-039 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Live access to personal data in sources. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-166, AIAD-153, AIAD-133
**Scope note (MOCO scope, Management 2026-11-30; Tech Lead decision 2026-11-30):** MOCO contacts stay an excluded *sync* area: AIAD never syncs or stores them. Live lookups of MOCO contact details are allowed (Tech Lead 2026-11-30): a live lookup is not a sync, and AIAD stores nothing from it. `live_lookup_moco` covers time entry descriptions (the existing `MocoConnector.live_lookup("time_entry_description", ...)`) and contact details (new kind `contact`). The per-tenant MOCO area config (AIAD-266) gates the sync only, not the live lookup. HubSpot is not affected.
**Branch:** `feat/AIAD-167-live-lookup-moco-hubspot` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`live_lookup_moco` (time entry descriptions and contact details, fetched at question time, never stored) and `live_lookup_hubspot` (contacts, notes, emails, activity) on the same framework. MOCO path: prefer the MOCO MCP server if OQ-26 (`docs/open-questions.md`, MOCO MCP vs API) shows that its one-time login holds unattended; otherwise use the read-only MOCO API (OQ-26 proposed default).

## Context
- Files to change or add:
  - connector `live_lookup()` in `connectors/moco` and `connectors/hubspot`
  - `backend/src/aiad/connectors/moco/connector.py`: today `live_lookup()` accepts only `kind == "time_entry_description"` with a numeric ref and reads `GET /activities/{id}`. Add `kind == "contact"` with a numeric ref (API path: `GET /contacts/people/{id}`). Return only the fields the answer needs (name, role or position, company name, work email and work phone); never the home address or birthday (REQ-077 never-store list also applies to what the tool returns into the chat).
  - `backend/tests/agent/tools/test_live_lookup_moco_hubspot.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-039`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## MOCO path (OQ-26)
- OQ-26 is open in `docs/open-questions.md`. Check its status when you start. If it says the MOCO MCP server works unattended for the tenant, call the MOCO MCP server for the contact and description lookups behind the same `live_lookup()` interface, and note the check result in the PR. If it is still open or says MCP does not work, use the read-only MOCO API through the existing `SourceClient` (GET only, rate budget). Do not block the task on OQ-26.

## Constraints
- A live lookup result is never written to `raw`, `core`, `curated`, the index or the logs. Log the kind and the outcome only, never the content.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a MOCO or HubSpot lookup, when it ends, then nothing is stored in `raw`, `core` or `curated` (REQ-039).
- [ ] Given a question that needs a MOCO contact's details and the default MOCO area config (contacts not synced), when the agent answers, then it calls `live_lookup_moco` with kind `contact`, the call recorder shows one read-only request, and no contact record exists in `raw`, `core` or `curated` afterwards (REQ-039).
- [ ] Given an unsupported kind or a non-numeric ref, when `live_lookup_moco` runs, then it raises and sends no request.
- [ ] Tests: Integration tests; names contain REQ-039. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-039")`, or `REQ-039` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_live_lookup_moco_hubspot.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-167 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
