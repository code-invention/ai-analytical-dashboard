# AIAD-416: Decide and apply the Firefox rule for the axe scan: scan in Firefox or state Chromium only

**Story:** AIAD-88 · **Requirement IDs:** REQ-076, REQ-083 · **Labels:** qa · **Estimate:** S · **Sprint:** not planned (rank 2914)
**Risk:** risk:low — An e2e test change or a wording change in briefs. No product code, no CI workflow change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (the Tech Lead decided on 2026-12-08: option b)
**Branch:** `test/AIAD-416-firefox-axe` (option a) or `docs/AIAD-416-axe-browser-wording` (option b) off `development` · **Approx. changed lines:** 80 · **Tokens:** ≈0.5M
**Planned:** 2026-12-08 (planner), from the PR #289 review (AIAD-202, head b019301, scope note) and the AIAD-187 PR #256 review (finding 3).

## Decision (Tech Lead)
- Status: **decided, option (b)** (Tech Lead 2026-12-08, main session, on PR #294). Keep the Firefox axe skip. The written rule is "axe in Chromium; end-to-end tests in Chromium and Firefox". The planning PR #294 applied the wording change, so this task is done with that PR.
- Option (a): scan in Firefox on each route that does not crash.
- Option (b): keep the Firefox skip, and change the written rule to "axe scan in Chromium; e2e in Chromium and Firefox".
- Planner recommendation: (b). Axe checks the DOM, the ARIA attributes and the computed contrast, which are the same in both browsers for this app, so the Chromium scan finds the same violations. The crash (AIAD-295) has no known cause, so (a) can make CI flaky. (a) is the better choice if the Tech Lead wants a Firefox scan as evidence for REQ-083.

## Goal
The e2e suite and the written rule agree on the axe scan in Firefox.

## Context
- `frontend/e2e/a11y.spec.ts` (about lines 155-156): `if (browserName !== 'firefox') await checkAxe(page);`, with the comment "Axe crashes the Firefox page on several screens (AIAD-318 to AIAD-322)". So Firefox skips the scan on every route. CI runs the spec in both projects (`.github/workflows/ci.yml`, about line 307: `--project=chromium --project=firefox`).
- AIAD-295 (bug, `backlog`) tracks the root cause of the Firefox content-process crash in the axe scan. `frontend/e2e/chat.spec.ts` has a Firefox-only `.exclude()`. The AIAD-187 review asked that the comment point at AIAD-295.
- Briefs say "the axe-core suite of AIAD-187 (Chromium and Firefox)", for example `docs/tasks/AIAD-191.md`, `AIAD-202.md`, `AIAD-212.md`, `AIAD-337.md` and `AIAD-373.md`; also items of AIAD-389, AIAD-397 to AIAD-399, AIAD-402, AIAD-405, AIAD-406 and AIAD-408, and `docs/plan.md` (AIAD-187 and AIAD-389 rows). Find all with `grep -rn "Chromium and Firefox" docs`. REQ-076 names no browser. `docs/architecture.md` (REQ-083 row, about line 427) names the e2e suite per browser, not axe.
- **Option (a):** remove the general skip. Keep a named list of the routes that crash in Firefox, each with a comment that points at AIAD-295, and skip the scan only for them. Run the spec in Firefox at least three times to find the crashing routes. If more than half of the routes crash, stop and report to the Orchestrator.
- **Option (b):** keep the skip and change its comment to point at AIAD-295. Change the wording to "axe-core suite of AIAD-187 (scan in Chromium; e2e in Chromium and Firefox)" in every brief and item that is not `done`, and in `docs/plan.md`. Do not edit briefs or items of tasks that are `in_progress` or `in_review`; add a comment to their items with the `work-tracker` skill.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-076`, `### REQ-083`.

## Constraints
- Do not change `.github/workflows/`, `.claude/` or another Tech Lead merge path. Do not lower the 0 serious or critical rule.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The root cause of the Firefox crash: AIAD-295.

## Done when
- [ ] The Tech Lead decision is recorded in this brief and in item AIAD-416.
- [ ] Option (a): the a11y spec scans in Firefox on every route that is not on the named crash list; each list entry points at AIAD-295; 0 serious or critical violations in both browsers (REQ-076).
- [ ] Option (b): `grep -rn "Chromium and Firefox" docs` finds no brief, item or plan row of an open task that says that axe scans in Firefox; the skip comment points at AIAD-295.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/a11y.spec.ts --project=chromium --project=firefox` (against the local Compose stack, as in CI).
- [ ] CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-416 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
