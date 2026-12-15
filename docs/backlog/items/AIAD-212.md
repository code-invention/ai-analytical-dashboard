---
key: AIAD-212
type: task
title: Build the onboarding checklist screen
status: done
parent: AIAD-97
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 3220
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/413
---
## Goal
Admins see and complete the checklist per tenant; incomplete items show in text and block the connector screen with an explanation.

Brief: [docs/tasks/AIAD-212.md](../../tasks/AIAD-212.md) · Requirements: REQ-085 · Sprint: 3 · Branch: `feat/AIAD-212-onboarding-checklist-screen`

## Areas likely touched
- `frontend/src/routes/admin/onboarding.tsx`, test file

## Acceptance checks
- Given an incomplete checklist, when the connector screen opens, then it explains the block (REQ-085).

## Dependencies
- AIAD-211
- AIAD-202
- AIAD-376

## Log
- 2026-11-10 (planner): created
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: Q6 (a): stays in sprint 3. Planner: scope widened with the checklist links and the Data sources page block (REQ-085, REQ-088); estimate S to M.
- 2026-12-10 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-15 (orchestrator): ready -> in_progress
- 2026-12-15 (frontend-engineer): in_progress -> in_review
- 2026-12-15 (frontend-engineer): PR #413 review notes. (1) Size: about 730 changed lines against the aim of 400; about 390 are source, the rest are tests and e2e. (2) Extra link beyond the brief: the open excludedPages item links to /admin/excluded-pages. (3) Tech Lead check: REQ-088 and the brief withhold Connect while a configuration item is open, also for a live tenant (migration 0056 case); the API and the runbook sentence 'A live tenant keeps its connections' differ. The screen follows the requirement. Existing connections and Manage stay available.
- 2026-12-15 (frontend-engineer): Deviation from the brief: the open 'Review clients' step links to /admin/data-sources, not to /admin/data-sources/$source/review-clients. The step opens when TeamOS or HubSpot has unlinked records, and the overview data has no per-source count. A fixed TeamOS link would send a HubSpot-only tenant to an empty page. Each card on the Data sources page has its own review link.
- 2026-12-15 (orchestrator): in_review -> done
- 2026-12-15 (orchestrator): Follow-ups from the PR #413 review (APPROVE on 0776205f): a specific message when a save would clear a done item of a completed checklist (422); an expected-tenant check on admin writes for a switch in a second tab (all admin forms). Tech Lead check: a live tenant with open setup items loses Connect in the UI (REQ-088), but the API allows it. Size about 900 lines, about 390 of them source.
