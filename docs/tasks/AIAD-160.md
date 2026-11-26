# AIAD-160: Create the append-only audit log and the agent audit callback

**Story:** AIAD-67 · **Requirement IDs:** REQ-055, REQ-082 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Audit of personal data access. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-115, AIAD-144
**Branch:** `feat/AIAD-160-audit-event-callback` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
`app.audit_event` (user, tenant, time, request ID, step type question|model_call|tool_call|sql|approval, tool name, input summary, tokens in/out, cost, duration, status) with INSERT and SELECT only for `aiad_app`; a LangGraph callback writes one row per question, model call, tool call and SQL query, including failed and stopped answers.

## Context
- Files to change or add:
  - `backend/migrations/versions/0018_audit_event.py`
  - `backend/src/aiad/audit/writer.py`, `audit/callback.py`
  - `backend/tests/audit/test_audit.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-055`, `### REQ-082`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Metric definition approvals (AIAD-142, Tech Lead decision 2026-11-26): approving a version in `app.metric_definition` (`POST /api/metrics/{key}/versions/{v}/approve`) must write an audit event (actor, tenant, metric key, version, time). Until this task lands, the approved row itself (approver, approved_at; text not updatable, no delete) is the only record.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Only `app.purge_audit()` (SECURITY DEFINER, owner `aiad_owner`) deletes rows (retention task).
- Migration 0001 (AIAD-114) gives `aiad_app` default read/write on new tables in `app`. This migration must revoke UPDATE and DELETE on `app.audit_event` from `aiad_app`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an answered question with two tool calls and one SQL query, when it ends, then four or more rows exist with tokens, cost and duration (REQ-055).
- [ ] Given a stopped answer, when it ends, then a row with status `stopped` exists.
- [ ] Given `aiad_app` or `aiad_ai`, when it runs UPDATE or DELETE on `app.audit_event`, then Postgres rejects it.
- [ ] Tests: Integration tests; names contain REQ-055. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-055")`, or `REQ-055` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/audit/test_audit.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-160 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
