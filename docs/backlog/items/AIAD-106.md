---
key: AIAD-106
type: task
title: Replace the CI placeholder with stack lint, tests, coverage gate, secret
  scan and audits
status: done
parent: AIAD-82
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1030
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/16
---
## Goal
`ci.yml` runs on every PR: backend ruff + mypy + pytest with a PostgreSQL 16 + pgvector service, frontend lint + typecheck + Vitest, coverage >= 80% on changed lines, secret scan, `pip-audit` and `npm audit` (high and critical fail; changed from critical by the PR #16 review, Tech Lead merge confirms), the existing SBOM job over both lockfiles, plus a PR template with the review checklist.

Brief: [docs/tasks/AIAD-106.md](../../tasks/AIAD-106.md) · Requirements: REQ-070, REQ-078, REQ-066 · Sprint: 1 · Branch: `ci/AIAD-106-ci-stack-checks`

## Areas likely touched
- `.github/workflows/ci.yml` (job `build-test`; keep `validate-project` and `sbom`)
- `.github/pull_request_template.md` (checklist: REQ IDs, tests, no real data in repo/tests/fixtures/prompts (REQ-078), no secrets (REQ-070), risk label, threat note for `risk:high`)
- `project/project.yaml` `commands:` (install, lint, test, build)
- `.gitleaks.toml` or equivalent config (MIT-licensed scanner)

## Acceptance checks
- Given a PR, when CI runs, then lint, types, unit and integration tests, the coverage gate, the secret scan and the audits run and block the merge on failure.
- Given a commit that contains a test secret pattern, when the secret scan runs, then CI fails (verify on a throwaway branch, do not merge it).
- `node scripts/validate-project.mjs` passes with the filled `commands:`.

## Dependencies
- AIAD-104
- AIAD-105

## Log
- 2026-11-10 (planner): created
- 2026-11-12: backlog -> in_progress
- 2026-11-12 (orchestrator): in_progress -> in_review
- 2026-11-12 (orchestrator): PR #16: https://github.com/code-invention/ai-analytical-dashboard/pull/16
- 2026-11-12 (orchestrator): in_review -> done
