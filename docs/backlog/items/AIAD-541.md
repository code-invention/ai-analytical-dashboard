---
key: AIAD-541
type: bug
title: "Browser tests: the contrast scan can run while a button colour still
  fades, so the frontend job fails at random"
status: done
parent: AIAD-187
labels:
  - frontend
  - risk:low
estimate: XS
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/469
---
Environment: CI (job `frontend`, Chromium); `development` at `57eb3447` (2026-12-24). No effect on a user.

Requirements: REQ-076 · Risk: risk:low

## Steps to reproduce
1. Run the job `frontend` of `ci.yml` some times.
2. Read the result of `e2e/screens/aiad-322.spec.ts`, test "Arrange on shows the layout buttons on every widget".

## Expected / Actual
- Expected: the contrast scan reads the colours that the page keeps.
- Actual: the test fails at random with the axe rule `color-contrast` on the button "Arrange": contrast 2.63, text `#b1b1b1` on `#66676a`. These are colours in the middle of a fade. The job failed on 2026-12-24 for PR #462 (first run) and on `development` after the merge of PR #461. Each time the second run passed without a change. On `development` the failed job stopped the Dev deploy of the merge.
- Cause: a button fades its colours while the pointer is on it (`components/ui/button.tsx`). The test selects "Arrange", so the pointer stays on the button while it turns into its pressed state. `checkAxe` (`e2e/support/screens.ts`) starts the scan at once. If the scan runs in the 150 ms of the fade, it reads colours that no user sees for longer than that.

## Fix
- `checkAxe` waits until no CSS transition runs, then it scans. The scan then reads the final colours on each of the pages that call it.
- No change to the product code.

## Acceptance checks
- Given a button that changes its variant under the pointer, when `checkAxe` runs at once, then it reports no contrast violation of the fade (REQ-076).
- Given a page with a real contrast problem, then `checkAxe` still fails.

Severity: minor

## Log
- 2026-12-24 (main-session): created
- 2026-12-24 (main-session): backlog -> in_progress
- 2026-12-24 (main-session): in_progress -> in_review
- 2026-12-24 (main-session): Review of PR 469 (APPROVE, 3 findings): the test of a kept colour now asserts the contrast finding. Possible follow-up from the review, not done here: the scan can also wait for finite keyframe animations (the pop of a dialog or a menu, the rise of a toast).
- 2026-12-24 (main-session): in_review -> done
