# AIAD-107: Align ai-usage-policy.md and prd.md with ADR-005, 008, 009, 010 and 011 (Gate 2 decision 13)

**Story:** AIAD-91 · **Requirement IDs:** REQ-079, REQ-078, REQ-070, REQ-064 · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Rewrites the policy on personal data (real data in Dev, Staging and prompts; model inputs outside the EU), the Production deploy and approval controls, and the AIAD-99 deadline (PR #15 review). The Tech Lead merges it (ADR-014).
**Depends on:** none
**Branch:** `docs/AIAD-107-align-policy-prd-adrs` off `development`
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`)

## Goal
The policy and the PRD no longer conflict with the Tech Lead's Gate 2 decisions (architecture §14 items 1, 2, 3, 10, 11 and 12).

## Context
- Files to change or add:
  - `docs/ai-usage-policy.md` §1 (runtime AI: standard OpenAI API, `store=false`, no DPA by Tech Lead decision; ADR-005), §2 (real data in Dev/Staging and per-task agent permission; ADR-008; `client_data_allowed: true`), §3 (app secrets in `/opt/stacks/aiad-<env>/.env`; ADR-009)
  - `docs/prd.md` §7 Hosting (no auto-deploy `deploy.yml`; manual `deploy-prod.yml`, ADR-010), §7 Delivery process (GitHub Free compensating controls instead of branch protection/CODEOWNERS; ADR-010), Dev/Staging before Sprint 1 (ADR-011), per-environment deploy key names (ADR-009), Staging "every working day" (OQ-32), §7/§9 change-request wording (third tenant needs none; cuts follow §9), EU AI provider wording at lines ~262, 288, 373, 400, 416, 444
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-079`, `### REQ-078`, `### REQ-070`, `### REQ-064`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- ASD-STE100 style.
- Change only the conflicting text; keep section numbers.
- Each changed paragraph names the ADR it follows.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Any change of scope or requirement text in `docs/requirements.md`.

## Done when
- [ ] Given the two documents, when a reviewer reads architecture §14 items 1–3 and 10–12, then no listed conflict remains.
- [ ] Given the policy, when it names the runtime AI provider, then it matches ADR-005 and REQ-079.
- [ ] Tests: No code. Reviewer checks with `grep -n "EU data residency\|DPA\|deploy.yml\|client_data_allowed: false" docs/prd.md docs/ai-usage-policy.md` and confirms each hit is intended. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-079")`, or `REQ-079` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `grep -n "client_data_allowed: false" docs/ai-usage-policy.md; test $? -eq 1`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-107 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
