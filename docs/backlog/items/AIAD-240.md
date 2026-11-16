---
key: AIAD-240
type: task
title: Upgrade to ESLint 10 when eslint-plugin-jsx-a11y supports it; remove the
  Dependabot hold
status: backlog
parent: AIAD-76
labels:
  - devops
  - frontend
  - risk:high
estimate: S
---
## Goal
Dependabot ignores semver-major updates of `eslint` and `@eslint/js` (AIAD-237), because `eslint-plugin-jsx-a11y` 6.10.2 accepts `eslint` up to `^9` only. When a plugin release accepts ESLint 10, upgrade `eslint` and `@eslint/js` together, fix the new lint findings, and remove the two ignore rules from `.github/dependabot.yml`. Check the plugin's peer range at each sprint start.

## Areas likely touched
- `frontend/package.json`, `frontend/package-lock.json`, `frontend/eslint.config.js`
- `.github/dependabot.yml`

## Acceptance checks
- `npm ci` and `npm run lint` pass in `frontend/` with ESLint 10 and the accessibility plugin.
- The two ESLint ignore rules are gone from `.github/dependabot.yml`.

## Dependencies
- AIAD-237

## Log
- 2026-11-16 (orchestrator): created
