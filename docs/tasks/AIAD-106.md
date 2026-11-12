# AIAD-106: Replace the CI placeholder with stack lint, tests, coverage gate, secret scan and audits

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-078, REQ-066 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Changes a GitHub workflow; ADR-010 requires the Tech Lead to review workflow changes by hand (PR #6 review).
**Depends on:** AIAD-104, AIAD-105
**Branch:** `ci/AIAD-106-ci-stack-checks` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`)

## Goal
`ci.yml` runs on every PR: backend ruff + mypy + pytest with a PostgreSQL 16 + pgvector service, frontend lint + typecheck + Vitest, coverage >= 80% on changed lines, secret scan, `pip-audit` and `npm audit` (high and critical fail; changed from critical by the PR #16 review, Tech Lead merge confirms), the existing SBOM job over both lockfiles, plus a PR template with the review checklist.

## Context
- Files to change or add:
  - `.github/workflows/ci.yml` (job `build-test`; keep `validate-project` and `sbom`)
  - `.github/pull_request_template.md` (checklist: REQ IDs, tests, no real data in repo/tests/fixtures/prompts (REQ-078), no secrets (REQ-070), risk label, threat note for `risk:high`)
  - `project/project.yaml` `commands:` (install, lint, test, build)
  - `.gitleaks.toml` or equivalent config (MIT-licensed scanner)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-070`, `### REQ-078`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Do not disable or weaken existing checks.
- Cache uv and npm to save GitHub Free minutes (architecture §14 item 18).
- Pin action versions.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Compose check (separate task)
- Image build and deploy (deploy workflows task).

## Done when
- [ ] Given a PR, when CI runs, then lint, types, unit and integration tests, the coverage gate, the secret scan and the audits run and block the merge on failure.
- [ ] Given a commit that contains a test secret pattern, when the secret scan runs, then CI fails (verify on a throwaway branch, do not merge it).
- [ ] `node scripts/validate-project.mjs` passes with the filled `commands:`.
- [ ] Tests: CI run on the PR is the evidence; add a small `scripts`-side or pytest test only if a helper script is added. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-070")`, or `REQ-070` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `node scripts/validate-project.mjs && gh workflow view ci (CI green on the PR)`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-106 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
