---
key: AIAD-105
type: task
title: Scaffold the React frontend with the app shell and English UI
status: done
parent: AIAD-95
labels:
  - frontend
  - risk:high
  - sprint-1
estimate: M
rank: 1020
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/14
---
## Goal
A Vite + React + TypeScript app with TanStack Router and Query, shadcn/ui (Tailwind), an accessible app shell (header, navigation, main landmark, visible focus), English strings, a min width of 1280 px, and Vitest + Playwright set up for Chromium and Firefox.

Brief: [docs/tasks/AIAD-105.md](../../tasks/AIAD-105.md) · Requirements: REQ-083, REQ-076 · Sprint: 1 · Branch: `chore/AIAD-105-frontend-scaffold-shell`

## Areas likely touched
- `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/eslint.config.js`
- `frontend/src/main.tsx`, `frontend/src/routes/__root.tsx` (shell), `frontend/src/routes/index.tsx`
- `frontend/playwright.config.ts` (projects chromium, firefox; Edge uses Chromium)
- `frontend/e2e/shell.spec.ts`, `frontend/src/**/*.test.tsx`

## Acceptance checks
- Given the app shell, when axe-core runs on it, then it reports no serious or critical violation.
- Given only a keyboard, when a user tabs through the shell, then every control gets a visible focus.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (planner): backlog -> ready
- 2026-11-11: ready -> in_progress
- 2026-11-11: in_progress -> in_review
- 2026-11-12 (orchestrator): in_review -> done
