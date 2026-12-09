# AIAD-200: Receive verified Jira and HubSpot webhooks with replay protection and fetch the current record (Could)

**Story:** AIAD-26 · **Requirement IDs:** REQ-014, REQ-015, REQ-075 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Unauthenticated public endpoint. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-128, AIAD-134, AIAD-153
**Branch:** `feat/AIAD-200-verified-webhooks-replay` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`)

## Goal
`POST /api/webhooks/{source}/{tenantKey}` verifies the source signature with the per-tenant secret (encrypted in the database), rejects replays, enqueues a high-lane fetch job keyed by source and record ID, and never trusts the payload; hourly polling stays as backup; `WEBHOOKS_ENABLED=false` in Dev.

## Context
- Files to change or add:
  - `backend/src/aiad/api/webhooks.py`, `backend/src/aiad/sync/webhook_verify.py`
  - `backend/migrations/versions/<NNNN>_webhook_delivery.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message; `app.webhook_delivery`: tenant, source, delivery ID, received_at; unique)
  - `backend/tests/api/test_webhooks.py`
  - `deploy/README.md` (Staging `vhost.d` per-path allow, architecture §14 item 22)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-014`, `### REQ-015`, `### REQ-075`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: use the next free revision; `/sprint` gives the number in the delegation message. The head on `development` is 0045 on 2026-12-09. At rebase, set `down_revision` to the current head on `development`; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Review finding 5 (PR #5), acceptance criteria here: (a) HMAC-SHA256 over the timestamp and the raw body (HubSpot v3: method + URI + body + timestamp; Jira: the secret-based signature header), compared in constant time; (b) reject a timestamp older than 5 minutes or more than 1 minute in the future; (c) store the delivery or event ID in `app.webhook_delivery` with a unique key and reject a second delivery with 200 + no job (idempotent), entries purged after 24 hours; (d) the job dedupe key (source, entity, record ID) makes duplicates harmless even with a new delivery ID.
- Return 401 without detail on any verification failure; never log the body.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a wrong or missing signature, when received, then 401 and no job (REQ-014).
- [ ] Given a valid request replayed after 6 minutes, when received, then it is rejected and no job is created.
- [ ] Given the same delivery ID twice within 5 minutes, when received, then one job exists and stored data equals one delivery.
- [ ] Given a lost webhook, when the next hourly poll runs, then the change is stored (REQ-015).
- [ ] Given Dev, when the path is called, then 404.
- [ ] Tests: Integration tests with signed synthetic requests and a frozen clock; names contain REQ-014, REQ-015. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-014")`, or `REQ-014` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_webhooks.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-200 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
