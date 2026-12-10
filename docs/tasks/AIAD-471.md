# AIAD-471: Check the sprint-3 screens against the design Artifact and file the differences

**Story:** AIAD-88 · **Requirement IDs:** REQ-076 (and the requirement of each screen, in the table below) · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 3405)
**Risk:** risk:low — a design comparison plus small token and spacing fixes in existing components; no data, auth or configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-471-artifact-design-check` off `development` · **Approx. changed lines:** 150 to 350 (the comparison file plus small fixes) · **Tokens:** ≈1.0M
**Planned:** 2026-12-10 (planner round 3 of sprint 3).

## Why this task exists
- On 2026-12-09 the Orchestrator decided that sprint-3 frontend agents do not read the design Artifact, because the read needed a permission prompt that nobody answered in the continuous run. The agents used the board PNG files in `docs/design/boards/` and the existing components.
- On 2026-12-10 the Tech Lead reversed that decision in person (`docs/plan.md`, section "Tech Lead decisions 2026-12-10"). The design source for every UI task is the design Artifact at `design.url` in `project/project.yaml`, as the `engineering-standards` skill says (section "Design system").
- The boards in the Artifact can be newer than the PNG copy in the repository. So the screens of these PRs can differ from the design source. This task finds the differences.

## Goal
Each sprint-3 screen that was built from the board PNG files has one written comparison against the design Artifact. Small differences (tokens or spacing only) are fixed in this PR. Each larger difference is a bug item with the label `frontend`.

## Context
- Design source (read with the artifact tools, for example `list_files` and `read_file` with the slug of `design.url` in `project/project.yaml`; tokens and component rules also at `design.design_system_url`):
  - Screens: `project/Admin.dc.html`, `project/Dashboards.dc.html`, `project/AIApp.dc.html`, `project/Navigation.dc.html`.
  - Patterns: `project/Components.dc.html`, `project/States.dc.html`, `project/Layout.dc.html`, `project/Responsive.dc.html`, `project/Typography.dc.html`, `project/Color.dc.html`, `project/Guidelines.dc.html`, `project/Implementation.dc.html`.
  - Tokens: `project/ds/code-invention/tokens.json`. The code copy is `frontend/src/index.css` (theme block, AIAD-279) with the test `frontend/src/design-tokens.test.ts`.
- If a read of the Artifact fails, stop the work and write a comment on this item with the failed link (`engineering-standards` skill). Do not use the board PNG files as a replacement.
- Existing screenshots: `docs/design/screens/<key>/` (for example `aiad-203`, `aiad-206`, `aiad-382`, `AIAD-387`, `AIAD-388`, `aiad-418`, `aiad-420`, `aiad-433`). Take a new screenshot (Playwright, 1280 px wide) only when a screen has none.
- Screens in scope: the merged sprint-3 frontend PRs of 2026-12-09 and 2026-12-10 that did not read the Artifact. Confirm the list with `git log origin/development --since=2026-12-09 --first-parent --oneline` and the "Design" lines of each PR body (`gh pr view <n> --json body`). Start list (base `development` 5eeb73a2):

| Key | PR | Screen or change | Artifact files to compare |
| --- | --- | --- | --- |
| AIAD-203 | #325 | TeamOS excluded-pages screen | Admin, States |
| AIAD-192 | #326 | Table widget: sort, filter, group, page, export | Dashboards, Components |
| AIAD-382 | #331 | Manage panel of a data source | Admin, Components |
| AIAD-387 | #336 | Project mapping screen | Admin, Components |
| AIAD-388 | #343 | People mapping screen | Admin, Components |
| AIAD-383 | #348 | Jira deselect confirmation | Admin, States |
| AIAD-436 | #361 | Export CSV on table widgets | Dashboards |
| AIAD-418 | #368 | Dialog heading focus ring, 200% zoom footer | Components, States, Responsive |
| AIAD-433 | #371 | Standard dashboards notice and Create now | Admin, Dashboards |
| AIAD-206 | #372 | Admin audit log, AI usage, AI caps | Admin, AIApp |
| AIAD-425 | #373 | TeamOS nested lines with indent | the file that shows the screen |
| AIAD-440 | #375 | Updating cue on widgets | Dashboards, States |
| AIAD-195 | #378 | Drill-down panel and client links | Dashboards, Components |
| AIAD-442 | #381 | Manage panel confirm steps | Admin, States |
| AIAD-420 | #384 | Failed Create client next to the table | States |
| AIAD-423 | #393 | Connect dialog: TeamOS preselection, Finish | Admin, Components |
| AIAD-342 | #356 | Test code and one search timer: no visual change expected | one line only |
| AIAD-389 | (QA) | E2E spec only: no screen | one line only |

- Not in scope: AIAD-421 (PR #392). Its PR body says that it read `project/Components.dc.html`, `project/States.dc.html` and the tokens of the Artifact.
- Output file: `docs/design/artifact-check-sprint-3.md`. One section per row of the table: key, PR, screen, Artifact files read (with the version id that `list_files` returns), each difference (what the Artifact shows, what the screen shows), and the action: "fixed in this PR" or the key of the new bug item.

## Constraints
- A difference is "small" when the fix changes only a token, a spacing value or a class of an existing component, and all small fixes together stay under 400 changed lines. Fix these in this PR, each with its test or screenshot.
- Every other difference (layout, a missing component or state, a new pattern, a change of text or behaviour) is a bug item: `node scripts/backlog.mjs new bug "<what> on <screen>" --parent <story of the screen> --labels frontend,risk:low --by frontend-engineer` with the bug template of the `write-story` skill (Expected = the Artifact, Actual = the screen). No sprint label: the Tech Lead plans them.
- Never guess a style. Use the semantic tokens only; no raw hex value, font or arbitrary spacing.
- A design change is made in the Artifact first. If the screen is right and the Artifact lacks the pattern, write it as a comment on AIAD-474 (missing upload patterns) or on this item; do not change the Artifact.
- Synthetic data only in screenshots (ADR-008, REQ-078).

## Out of scope
- Screens of sprint 1 and sprint 2. The UI gap analysis `docs/design/ui-gap-analysis.md` covers them.
- Larger fixes: they are bug items (see Constraints).
- The keyboard and 200% zoom check of every page (AIAD-220).

## Done when
- [ ] Given each row of the table, when the reviewer opens `docs/design/artifact-check-sprint-3.md`, then the row has a comparison against the named Artifact files, or a line that says why no visual check is needed (REQ-076).
- [ ] Given a small difference, when the PR merges, then the screen uses the token or spacing of the Artifact, and a test or a screenshot in `docs/design/screens/AIAD-471/` shows it.
- [ ] Given a larger difference, when the comparison is written, then a bug item exists and the comparison names its key.
- [ ] End-to-end check: `cd frontend && npm run lint && npx vitest run && cd .. && for p in 325 326 331 336 343 348 356 361 368 371 372 373 375 378 381 384 393; do grep -q "#$p" docs/design/artifact-check-sprint-3.md || { echo "missing PR #$p"; exit 1; }; done`
- [ ] Tests named with the requirement IDs, lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-471 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
