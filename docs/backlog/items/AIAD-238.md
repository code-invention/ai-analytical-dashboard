---
key: AIAD-238
type: task
title: "Deploy workflows: SSH and job timeouts, branch guard on promote-staging,
  ADR-014 text"
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/35
---
## Goal
Close the low findings of the last PR #32 review: SSH and job timeouts on both deploy jobs, a `development` guard on the `promote-staging` plan job, and the ADR-014 and architecture §14 text after AIAD-111.

Brief: [docs/tasks/AIAD-238.md](../../tasks/AIAD-238.md) · Sprint: 1 · Branch: `ci/AIAD-238-deploy-timeouts-guard`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml`
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`, `docs/architecture.md`

## Acceptance checks
- `actionlint` is clean on the three workflows.
- `backlog.mjs check` and `validate-project.mjs` pass.

## Dependencies
- AIAD-111

## Log
- 2026-11-16 (orchestrator): created
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/35
- 2026-11-16: PR #35 merged at 52e820c. Branch guard verified: run 43883727591 (workflow_dispatch from test/AIAD-238-guard) skipped plan, build and deploy.
- 2026-11-16: in_review -> done
