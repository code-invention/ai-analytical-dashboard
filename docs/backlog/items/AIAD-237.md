---
key: AIAD-237
type: task
title: "Dependabot triage: hold ESLint 10 until eslint-plugin-jsx-a11y supports it"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/33
---
## Goal
Dependabot PRs #23 and #24 (ESLint 9 to 10) fail CI because `eslint-plugin-jsx-a11y` 6.10.2 only supports `eslint` up to `^9`. Dependabot now ignores semver-major updates of `eslint` and `@eslint/js` in `/frontend` until the plugin supports ESLint 10. Minor and patch updates continue.

Brief: [docs/tasks/AIAD-237.md](../../tasks/AIAD-237.md) · Sprint: 1 · Branch: `chore/AIAD-237-dependabot-triage`

## Areas likely touched
- `.github/dependabot.yml`

## Acceptance checks
- `dependabot.yml` ignores semver-major updates of `eslint` and `@eslint/js` in `/frontend`, with a comment naming the plugin; the file parses.
- `npm test --prefix scripts`, `backlog.mjs check` and `validate-project.mjs` pass.
- #23 and #24 are closed with a comment.

## Dependencies
- AIAD-236

## Log
- 2026-11-16 (orchestrator): created
- 2026-11-16: Created by the Orchestrator after the Tech Lead asked about #22 to #24 (2026-11-16); the Tech Lead accepted the recommendation: hold ESLint 10, handle #22 after PR #32.
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: PR #33 merged; #23 and #24 closed.
- 2026-11-16: in_review -> done
- 2026-11-16: Follow-up: AIAD-240 (upgrade to ESLint 10 and remove the hold), created in PR #41 (PR #39 review).
