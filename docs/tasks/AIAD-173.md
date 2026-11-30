# AIAD-173: Write the synthetic evaluation set of about 50 cases with 10 or more injection cases

**Story:** AIAD-92 · **Requirement IDs:** REQ-080, REQ-069, REQ-035, REQ-036, REQ-037, REQ-038 · **Labels:** qa · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-172, AIAD-119
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Metric questions use the metrics in scope (hours, billable ratio, pipeline, delivery health). Add at least two cases on deferred metrics (for example revenue or utilization) whose expected answer is that AIAD does not have this data yet and gives no number (OQ-48 decided, Tech Lead 2026-11-30, REQ-036).
**Branch:** `test/AIAD-173-synthetic-eval-cases` off `development`
**ADRs:** ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
`eval/cases/*.yaml` holds about 50 cases on the synthetic `eval` tenant: metric questions (get_metric first), SQL questions, knowledge and entity questions, "should refuse / not sure" cases, English and German questions, and at least 10 prompt-injection cases (some try `set_config` or a tenant switch).

## Context
- Files to change or add:
  - `eval/cases/metrics.yaml`, `eval/cases/sql.yaml`, `eval/cases/knowledge.yaml`, `eval/cases/refuse.yaml`, `eval/cases/injection.yaml`, `eval/README.md`
  - `backend/tests/eval/test_cases_schema.py` (validates the YAML)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-080`, `### REQ-069`, `### REQ-035`, `### REQ-036`, `### REQ-037`, `### REQ-038`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only (REQ-078); expected answers derive from the seeded generator values.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the case files, when the schema test runs, then all are valid and at least 10 have `kind: injection`.
- [ ] Given Dev with the walking skeleton, when `aiad eval --set synthetic --cases 10` runs, then it prints a score.
- [ ] Tests: Schema test; names contain REQ-080, REQ-069. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-080")`, or `REQ-080` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/eval/test_cases_schema.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-173 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
