---
key: AIAD-242
type: task
title: "CI: run skeleton.spec.ts against a Compose stack (headers, proxy, db ok)"
status: done
parent: AIAD-74
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/61
---
## Goal
`frontend/e2e/skeleton.spec.ts` checks the security headers, the nginx proxy and the "db ok" page, but it skips when `E2E_BASE_URL` is not set, and CI's E2E job uses `vite preview` (no nginx, no backend). Add a CI job that builds the `web` and `api` images, starts the Compose stack with `--env-file deploy/.env.example` and a CI-only override that publishes `web`, and runs the spec with `E2E_BASE_URL`. Then a `location` block that drops the inherited headers, or a broken proxy rule, fails CI.

Brief: [docs/tasks/AIAD-242.md](../../tasks/AIAD-242.md) · Requirements: REQ-062, REQ-068, REQ-084 · Sprint: 1 · Branch: `ci/AIAD-242-compose-e2e-job` · Workflow change: the Tech Lead pushes (ADR-014)

## Areas likely touched
- `.github/workflows/ci.yml` (workflow change: the Tech Lead pushes it, ADR-014)
- a CI-only Compose override (not `deploy/compose.yaml`)

## Acceptance checks
- The CI job runs `skeleton.spec.ts` against the Compose stack and fails when a security header is missing.
- A burst of 40 requests to `/health` from outside `web` gets some 429 responses, and every 429 still has the CSP, HSTS, `nosniff` and `Referrer-Policy` headers (REQ-068).
- `deploy/compose.yaml` keeps its rules (`scripts/check-compose.mjs` passes).

## Dependencies
- AIAD-113

## Log
- 2026-11-16 (orchestrator): created
- 2026-11-18 (planner): PR #53 review (Not verified): brief now allows CI-only placeholder values for AIAD_*_DB_PASSWORD (deploy/db-init/01-roles.sh uses :?) and for AI_PROVIDER and its settings. Compose passes an unset AI_PROVIDER as an empty string, which Settings rejects, so the job must set a valid provider with placeholders.
- 2026-11-18 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-19 (devops-engineer): ready -> in_progress
- 2026-11-19 (orchestrator): in_progress -> in_review
- 2026-11-23 (orchestrator): in_review -> done
