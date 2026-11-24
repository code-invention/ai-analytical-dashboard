# AIAD-256: Upgrade echarts 5.6.0 to 6.1.0 and keep REQ-024 identical rendering

**Story:** AIAD-36 · **Requirement IDs:** REQ-024 · **Labels:** frontend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:medium (major version of the charting library; visible output). No agent runs `git push`: end with local commits; the Tech Lead pushes.
**Depends on:** none
**Branch:** `chore/AIAD-256-echarts-6` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`frontend` uses echarts 6.1.0. Line and bar widgets render the same output in a dashboard cell and in a chat message (REQ-024). Theme, colours and accessibility do not change visibly.

## Context
- Tech Lead decision 2026-11-24: this task replaces Dependabot PR #76 (echarts 5.6.0 → 6.1.0).
- On #76, 2 snapshot tests fail in `frontend/src/widgets/WidgetRenderer.test.tsx` (the REQ-024 tests for line and bar).
- The ECharts wrapper is `frontend/src/widgets/EChart.tsx`. It imports from `echarts/core`, `echarts/charts`, `echarts/components` and `echarts/renderers`.

## Changes
1. Read the echarts 6 release notes and upgrade guide for breaking changes (default theme, colours, layout, imports, accessibility/aria). List the ones that affect this code in the PR body.
2. Bump `echarts` to 6.1.0 in `frontend/package.json` and update the lockfile with `npm install` (no other dependency changes).
3. Fix code for the breaking changes. If the default theme changed, keep the current look (for example pin the v5 palette or theme options in one place) unless the change is only cosmetic and accepted in the PR.
4. Keep REQ-024 true: the dashboard cell and the chat message must produce the same chart option and output. If snapshots change, update them only with a reason per snapshot in the PR body.
5. Check that the chart aria labels and the axe checks still pass.

## Done when
- `npm run lint --prefix frontend` and `npm test --prefix frontend` pass (coverage >= 80% on changed lines).
- The REQ-024 tests pass, and both render paths are proven equal.
- Local commits only. The Orchestrator closes #76 with a comment after this task's PR merges.
