---
key: AIAD-255
type: task
title: "Dependabot: ignore semver-major updates of actions/checkout"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:low
  - sprint-1
estimate: S
rank: 1510
---
## Goal
Dependabot ignores semver-major updates of `actions/checkout`, so the grouped actions PR no longer moves `claude.yml` off checkout v4. Tech Lead decision 2026-11-24. Brief: [docs/tasks/AIAD-255.md](../../tasks/AIAD-255.md) · Sprint: 1 · Branch: `chore/AIAD-255-dependabot-checkout-major`

## Areas likely touched
- `.github/dependabot.yml`

## Acceptance checks
- The github-actions entry ignores `actions/checkout` with `update-types: ["version-update:semver-major"]`; minor and patch updates still arrive.
- After the merge, `@dependabot recreate` on #75 gives a PR with only the setup-uv 10.4.0 bump.

## Dependencies
None.

## Log
- 2026-11-24 (orchestrator): created
- 2026-11-24 (devops-engineer): backlog -> in_progress
- 2026-11-24 (orchestrator): in_progress -> done
