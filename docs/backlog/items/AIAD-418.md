---
key: AIAD-418
type: bug
title: "Shared Dialog: show a focus ring on the heading, put the first focus on
  a useful control, and keep the footer in view at 200% zoom"
status: done
parent: AIAD-88
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2915
pr: "368"
---
Environment: dev; `development` at 1f74a57 (AIAD-406 merged in PR #309)

## Steps to reproduce
1. Focus ring: open a dialog that moves the focus to its heading (for example the connect dialog of AIAD-373 after a step change). Use the keyboard.
2. First focus: open the delete dialog of an AIAD client (AIAD-406) or the link dialog of an unlinked record (AIAD-405, PR #313).
3. Height: open the connect dialog at 200% zoom (640 x 400 CSS px, ADR-015) and go to the TeamOS list step (AIAD-374, PR #315).

## Expected / Actual
1. Expected: the focused heading shows a visible focus ring (REQ-076, WCAG 2.4.7). Actual: `frontend/src/components/ui/dialog.tsx` line 76 has `outline-none focus-visible:outline-2`. In Tailwind v4, `outline-none` sets `--tw-outline-style: none`, and `focus-visible:outline-2` sets only the width. The outline style stays `none`, and the classes override the base `:focus-visible` rule in `frontend/src/index.css`. The heading shows no focus ring.
2. Expected: the first focus goes to the heading or to the first useful control (a field, or the safe action), as in the design system. Actual: `showModal()` puts the focus on the first focusable element. In the delete and link dialogs that is the "Close" button in the header.
3. Expected: the dialog fits the viewport. The header and the footer buttons stay in view, and only the body scrolls. Actual: the native dialog scrolls as one block. At 200% zoom the footer ("Next") is below the first screen (PR #315 body, open point 7, `compare-teamos-list-200pct.png`).

Fix direction (one PR, in the shared component):
- Heading: drop `outline-none focus-visible:outline-2` and use the base `:focus-visible` rule, as `card.tsx` does since AIAD-373. Or add `focus-visible:outline-solid` and the focus-ring colour token.
- First focus: the Dialog focuses the heading on open, unless the caller moves the focus to a field (as the rename and connect dialogs do). Keep the focus return to the opener.
- Height: `max-h-[calc(100dvh-2rem)]` (or a token value) on the dialog, a flex column, `overflow-y-auto` on the body, and the header and footer outside the scroll area.
- Tests: a jsdom test for the first focus, and a Playwright check at 640 x 400 that "Next" is in the viewport without a scroll. Retake the connect dialog screenshots at 200%.

Severity: minor (keyboard and zoom users can still finish each flow, but WCAG 2.4.7 and the REQ-076 rule for 200% text size (ADR-015) fail)

Linked story: AIAD-88, requirements: REQ-076

Risk: risk:low (shared UI component, no data path) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #308 review, round 2 finding 2 and its `Tech Lead check:` line (`dialog.tsx:76`); PR #315 body, open point 7 (200% height); main-session check of PR #309 and PR #313 (first focus on "Close").

Planning (2026-12-09): brief `docs/tasks/AIAD-418.md` · ≈180 lines · ≈1.0M tokens. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `frontend/src/components/ui/dialog.tsx` and `frontend/src/components/ui/overlays.test.tsx`.
- `frontend/src/features/mapping/mapping.test.tsx`, `frontend/src/features/data-sources/connect-dialog.test.tsx`: first-focus assertions only.
- `frontend/e2e/screens/aiad-418.spec.ts` (new) and `docs/design/screens/aiad-418/` (new).

## Dependencies
- AIAD-374 (PR #315 changes `dialog.tsx`)
- AIAD-405 (PR #313 adds the link dialog)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): WCAG 1.4.10 references replaced: the 640 x 400 check traces to the REQ-076 200% text-size rule and ADR-015 (PR #327 review round 2)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09: PR #368
- 2026-12-09 (orchestrator): in_review -> done
