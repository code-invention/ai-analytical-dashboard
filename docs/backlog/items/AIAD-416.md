---
key: AIAD-416
type: task
title: "Decide and apply the Firefox rule for the axe scan: scan in Firefox or
  state Chromium only"
status: done
parent: AIAD-88
labels:
  - qa
  - risk:low
estimate: S
rank: 2914
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/294
---
## Goal
The e2e suite and the written rule agree on the axe scan in Firefox. Either the suite scans in Firefox on each route that does not crash, or the open briefs and the plan say "axe scan in Chromium; e2e in Chromium and Firefox".

**Decision (Tech Lead 2026-12-08, main session, on PR #294): option (b).** Keep the Firefox axe skip. The written rule is "axe in Chromium; end-to-end tests in Chromium and Firefox". PR #294 changed the open briefs and items (state `backlog` or `ready`) and `docs/plan.md`, and pointed the skip comment in `frontend/e2e/a11y.spec.ts` at AIAD-295. Not changed: AIAD-377 and AIAD-408 (in flight), and the briefs and items of `done` tasks (history). No file under `.claude/` has this wording.

Brief: [docs/tasks/AIAD-416.md](../../tasks/AIAD-416.md) · Requirements: REQ-076, REQ-083 · Risk: risk:low · Estimate: S · Sprint: not planned (rank 2914) · Branch: `test/AIAD-416-firefox-axe` (a) or `docs/AIAD-416-axe-browser-wording` (b) · Approx. lines: 80 · Tokens: ≈0.5M

Source: PR #289 review (head b019301), scope note; AIAD-187 PR #256 review, finding 3.

## Areas likely touched
- `frontend/e2e/a11y.spec.ts` (about lines 155-156)
- Option (b): the open briefs that say "axe-core suite of AIAD-187 (Chromium and Firefox)", and `docs/plan.md`

## Acceptance checks
- Option (a): the a11y spec runs the axe scan in Firefox on every route except a named list of routes that crash, each with a reference to AIAD-295; 0 serious or critical violations (REQ-076).
- Option (b): no open brief and no plan row says that axe runs in Firefox; the comment in `a11y.spec.ts` points at AIAD-295.
- End-to-end check: `cd frontend && npx playwright test e2e/a11y.spec.ts --project=chromium --project=firefox`

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Stays in backlog: it needs a Tech Lead decision (option a or b in the brief) before it starts.
- 2026-12-08 (orchestrator): Tech Lead decision 2026-12-08 (main session, PR #294): option (b). Keep the Firefox axe skip; the rule is 'axe in Chromium; end-to-end tests in Chromium and Firefox'. PR #294 applies the wording to the open briefs and items and docs/plan.md, and points the skip comment at AIAD-295. AIAD-377 and AIAD-408 (in flight) and done tasks are not changed. No .claude/ file has this wording.
- 2026-12-08 (orchestrator): backlog -> done
