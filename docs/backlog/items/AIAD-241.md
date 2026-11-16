---
key: AIAD-241
type: task
title: Upgrade to TypeScript 7 when typescript-eslint supports it; remove the
  Dependabot hold
status: backlog
parent: AIAD-76
labels:
  - frontend
  - risk:high
estimate: M
---
## Goal
Dependabot ignores semver-major updates of `typescript` (AIAD-239), because `typescript-eslint` 8 does not accept TypeScript 7, the new native compiler. When `typescript-eslint` supports TypeScript 7, upgrade TypeScript, review the changed compiler defaults against `frontend/tsconfig.json`, fix the type errors, and remove the ignore rule from `.github/dependabot.yml`. Check the `typescript-eslint` peer range at each sprint start.

## Areas likely touched
- `frontend/package.json`, `frontend/package-lock.json`, `frontend/tsconfig.json`
- `.github/dependabot.yml`

## Acceptance checks
- `npm ci`, `npm run lint` (eslint and tsc), the unit tests and the build pass in `frontend/` with TypeScript 7.
- The TypeScript ignore rule is gone from `.github/dependabot.yml`.

## Dependencies
- AIAD-239

## Log
- 2026-11-16 (orchestrator): created
