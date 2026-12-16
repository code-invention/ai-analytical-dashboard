---
key: AIAD-220
type: task
title: Run the manual keyboard and 200% zoom check on every page before Gate 4
status: done
parent: AIAD-88
labels:
  - qa
  - risk:low
  - sprint-3
estimate: S
rank: 3300
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/418
---
## Goal
A tester uses every function with the keyboard only (chat, approvals, grid layout, uploads, admin) and checks every page at 200% text size on Chrome, Edge and Firefox; findings become bugs.

Brief: [docs/tasks/AIAD-220.md](../../tasks/AIAD-220.md) · Requirements: REQ-076, REQ-083 · Sprint: 3 · Branch: `test/AIAD-220-manual-keyboard-zoom-check`

## Areas likely touched
- `docs/qa/accessibility-check.md` (checklist and results)

## Acceptance checks
- Every page passes or has a filed bug with severity (REQ-076).

## Dependencies
- AIAD-187
- AIAD-199
- AIAD-206

## Log
- 2026-11-10 (planner): created
- 2026-11-12 (orchestrator): From the PR #18 review: record the WCAG 1.4.10 Reflow exception (ADR-015) in the checklist, so the Gate 4 pack lists it.
- 2026-12-10 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-15 (qa-engineer): ready -> in_progress
- 2026-12-15 (qa-engineer): in_progress -> in_review
- 2026-12-15: in_review -> done
