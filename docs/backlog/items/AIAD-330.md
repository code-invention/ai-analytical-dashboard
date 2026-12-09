---
key: AIAD-330
type: task
title: "Fix the non-blocking accessibility findings of the PR #212 and #213 reviews"
status: backlog
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal
Follow-up of the APPROVE reviews of PR #212 (AIAD-314) and PR #213 (AIAD-313). None of these findings blocked the merge.
- `frontend/src/routes/auth.test.tsx` (REQ-052 no-access test): it checks that there is no `button` named "Sign out", but Sign out is now a `menuitem`, so the check cannot fail. Assert that there is no "Account menu" button instead. In the same test, also assert that `/no-access` keeps its "Sign in" link: `expect(screen.getByRole('link', { name: /sign in/i })).toBeInTheDocument()` (added 2026-12-09 from the PR #297 review, round 1 finding 1; AIAD-410 kept the link but no test proves it).
- `frontend/src/components/ui/button.tsx`: with `asChild`, a disabled or loading Button still runs an `onClick` on the child (Radix `Slot` runs it first). Block it with `onClickCapture` and add a test.
- `frontend/src/components/ui/button.tsx`: the loading spinner keeps spinning under `prefers-reduced-motion`. Use `motion-safe:animate-spin`.
- `frontend/src/components/ui/tabs.tsx`: add an optional `panelId` to `TabItem`, so that pages can set `aria-controls` and the panel `id`.
- `frontend/src/components/shell/TopBar.tsx`: the sign-out error renders in the menu footer and disappears when the menu closes. Render it next to the menu.
- Optional: `menu.tsx`, ArrowUp on the trigger opens the menu with focus on the last item.

Requirements: REQ-052, REQ-076 · Sprint: not planned

## Areas likely touched
- `frontend/src/routes/auth.test.tsx`, `frontend/src/components/ui/button.tsx`, `frontend/src/components/ui/tabs.tsx`, `frontend/src/components/shell/TopBar.tsx`, `frontend/src/components/ui/menu.tsx` and their tests

## Acceptance checks
- Given the no-access page, when it renders, then the test fails if an "Account menu" button exists, and passes only when the "Sign in" link shows (REQ-052).
- Given `<Button asChild disabled>` with an `onClick` on the child, when the user clicks it, then the handler does not run.
- Given `prefers-reduced-motion: reduce`, when a loading Button renders, then the spinner does not animate (REQ-076).

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (orchestrator): created from the PR #212 and #213 reviews.
- 2026-12-09 (planner): goal extended: assert the Sign in link of /no-access (PR #297 review, round 1 finding 1)
