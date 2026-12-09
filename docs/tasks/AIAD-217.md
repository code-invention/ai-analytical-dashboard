# AIAD-217: Write the Locust load test and Playwright timing for dashboards, chat and fair share

**Story:** AIAD-83 · **Requirement IDs:** REQ-071, REQ-073, REQ-081, REQ-072 · **Labels:** qa · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-184, AIAD-185, AIAD-183, AIAD-162, AIAD-119, AIAD-207, AIAD-449
**Branch:** `test/AIAD-217-performance-load-tests` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`)

## Goal
A Locust (MIT) profile runs 50 users for 15 minutes (40 dashboard, 10 chat) against the Production stack before go-live with `seed-synthetic --scale perf` for 3 tenants × 24 months; Playwright measures navigation start to all widgets rendered for the three prebuilt dashboards; a contention scenario checks the 1/n fair share.

## Context
- Files to change or add:
  - `perf/locustfile.py`, `perf/README.md`
  - `frontend/e2e/perf-timing.spec.ts`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-071`, `### REQ-073`, `### REQ-081`, `### REQ-072`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only; the chat profile uses a provider stub or the eval tenant to cap cost.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Decision 2026-12-09 (Orchestrator under the standing instruction of the Tech Lead, docs/plan.md): this task delivers the scripts, their documentation and a SHORT smoke run. It does not deliver the 15-minute run with 50 users against the Production stack. Agents never touch Production, no Staging stack exists yet, and a local 50-user run proves nothing. The full run is a go-live step for people (follow-up item AIAD-458: "Run the AIAD-217 load test on the Production-like stack before go-live").
- How each "Done when" line is met: p95 < 2 s and error rate < 1% (REQ-071, REQ-073): scripts and thresholds now, measured result by the full run before go-live. 1/3 fair share (REQ-081): contention scenario and pass rule now, measured result by the full run before go-live. Tests, end-to-end command and lint: now (see the PR body). No threshold is claimed as met before it is measured.

## Follow-up items
- AIAD-458: people run the full load test on the Production-like stack before go-live.
- AIAD-459: CI runs `ruff check perf` and `pytest perf`; decision on the SBOM and audit of the `perf/` dependencies.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the run, when it ends, then the report shows p95 per prebuilt dashboard < 2 s (REQ-071) and error rate < 1% (REQ-073).
- [ ] Given 3 tenants at full chat load, when the run ends, then each got at least 1/3 of provider grants (REQ-081).
- [ ] Tests: This task is the test; scripts carry REQ-071, REQ-073 in their names. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-071")`, or `REQ-071` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `locust -f perf/locustfile.py --headless -u 50 -r 5 -t 15m --host $TARGET --csv perf/out`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-217 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
