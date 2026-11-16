---
key: AIAD-239
type: task
title: "Dependabot triage: hold TypeScript 7 until typescript-eslint supports it"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/41
---
## Goal
Dependabot PR #38 (TypeScript 5.9 to 7.0) fails CI because `typescript-eslint` 8.72.2 does not accept TypeScript 7. Dependabot ignores semver-major updates of `typescript` in `/frontend`; minor and patch updates continue.

Brief: [docs/tasks/AIAD-239.md](../../tasks/AIAD-239.md) · Sprint: 1 · Branch: `chore/AIAD-239-dependabot-typescript-hold`

## Areas likely touched
- `.github/dependabot.yml`

## Acceptance checks
- `dependabot.yml` ignores semver-major updates of `typescript` in `/frontend`, with a comment naming `typescript-eslint`; the file parses.
- `npm test --prefix scripts`, `backlog.mjs check` and `validate-project.mjs` pass.
- #38 is closed with a comment.

## Dependencies
- AIAD-237

## Log
- 2026-11-16 (orchestrator): created
- 2026-11-16: Created by the Orchestrator during Dependabot triage of #36 to #38 (2026-11-16), under the Tech Lead's standing decision to follow the Orchestrator's Dependabot recommendations.
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/41; follow-up upgrade item AIAD-241 (PR #41 review)
- 2026-11-16: PR #41 merged at 5d597cd; #38 closed.
- 2026-11-16: in_review -> done
