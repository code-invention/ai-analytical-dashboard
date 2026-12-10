---
key: AIAD-421
type: bug
title: "Client mapping dialogs: keep the focus after a failed delete, keep the
  link dialog open on a failed reload, close the test gaps and retake the 200%
  screenshots"
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2918
pr: "392"
---
Environment: dev; `development` at 1f74a57 (AIAD-406 merged in PR #309); AIAD-405 at PR #313 head 391898b

## Steps to reproduce
1. Delete error: open the delete dialog of an AIAD client with the keyboard. The API answers 500.
2. Link dialog: open the link dialog of an unlinked record (AIAD-405). The POST fails, and the reload of the clients list also fails.
3. Name length: rename a client to a name of 200 characters that has an emoji in it.
4. Screenshots: open `docs/design/screens/aiad-405/*-zoom200.png` and `docs/design/screens/aiad-406/*-zoom200.png`.

## Expected / Actual
1. Expected: after the error, the focus is on a control in the dialog (WCAG 2.4.3). Actual: `frontend/src/features/mapping/ClientDialogs.tsx` (about line 119) only calls `setError(s.failed)`. The Delete button was disabled while the request ran, so the browser dropped the focus.
2. Expected: the dialog stays open and shows the error. Actual: `ClientMapping.tsx` (PR #313, about line 399) renders the dialog only while `clients.isSuccess`. The mutation's `onSettled` reloads the lists before the dialog's `onError` runs. A failed reload sets `status: 'error'` (TanStack Query v5), so the dialog unmounts with no message, and the focus goes back to a trigger that is now disabled.
3. Expected: the client accepts every name that the API accepts. Actual: `trimmed.length > 200` (about line 38) counts UTF-16 code units. The API (`max_length=200`) counts code points, so the client refuses a valid name with an emoji.
4. Expected: the 200% screenshots are 1280 x 800 images of a 640 x 400 CSS px viewport at device scale factor 2 (ADR-015), as in `aiad-202` and `aiad-410`. Actual: they are 640 px wide at scale 1 (for example `aiad-406/delete-zoom200.png` is 640 x 400, `aiad-405/dialog-zoom200.png` is 640 x 800).
5. Test gaps in `frontend/src/features/mapping/mapping.test.tsx`: the 404 `it.each` (about line 409) does not assert the focus on the "AIAD clients" heading. The Cancel test (about line 362) asserts the focus only after Escape. No test covers the 422 branch of the rename dialog.
6. Nit: the link dialog shows a 403 or 500 as a field error (`aria-invalid`, red border, focus on the select). Keep the field-error style for 422 only, and show other errors as a dialog-level alert. Apply the same rule to the rename dialog.

Fix direction:
- Keep a ref to the Delete button and focus it in the error path. Add the assertion to "a 500 on delete".
- Gate the link dialog on `clients.data`, not on `clients.isSuccess`.
- Use `[...trimmed].length > 200`, with a test.
- Retake the 200% screenshots with `deviceScaleFactor: 2` in the screen specs.
- Add the three missing test assertions.

Severity: minor

Linked story: AIAD-29, requirements: REQ-017, REQ-076

Risk: risk:low · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #309 review, round 2 findings 2, 4 and 5, round 3 findings 1, 2, 3 and 4; PR #313 review, round 1 findings 1 and 4; main-session check of the 200% screenshots of PR #309 and PR #313.

Planning (2026-12-09): brief `docs/tasks/AIAD-421.md` · ≈230 lines · ≈1.0M tokens (corrected 2026-12-09 from ≈1.3M: M risk:low). No screen spec made the AIAD-405 and AIAD-406 screenshots; the task adds `frontend/e2e/screens/aiad-421.spec.ts`. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `frontend/src/features/mapping/ClientDialogs.tsx`, `frontend/src/features/mapping/ClientMapping.tsx` (the `LinkDialog` mount, line 399).
- `frontend/src/features/mapping/mapping.test.tsx`.
- `frontend/e2e/screens/aiad-421.spec.ts` (new); `docs/design/screens/aiad-405/*-zoom200.png` and `docs/design/screens/aiad-406/*-zoom200.png` (replaced).

## Dependencies
- AIAD-405
- AIAD-418 (the first focus of the dialogs changes there)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): Planned tokens corrected from 1.3M to 1.0M (M, risk:low rate; PR #327 review, finding 2). The cumulative columns in docs/plan.md are not recomputed.
- 2026-12-09 (frontend-engineer): backlog -> in_progress
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): the Artifact tool was not used. Compared the board files docs/design/boards/05-components-1.png, 05-components-2.png, 05-components-3.png and 06-interaction-states.png. They show the dialog, the red error caption under a field and the error state of an input. A dialog-level alert reuses the existing caption style of the delete dialog (text-caption, text-error-fg, role=alert): no new style. Decisions: (1) a 409 'Name taken' on rename stays a field error (it is about the name), a 422 is a field error, every other status is a dialog-level alert. (2) The Delete button gets the focus again in an effect that runs when the error shows, because the button is still disabled inside the onError callback. (3) The e2e spec writes the 200% screenshots (1280 x 800) and checks the PNG size.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on 8f81c721 (PR #392, review 2). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) the branch was built on the branch of AIAD-342 and the PR opened after PR #356 merged; (2) a 409 Name taken on rename stays a field error; (3) the 200% screenshots come from an own spec (640 x 400 viewport, scale 2) and are written to docs/design/screens only with UPDATE_SCREENS=1. After the Tech Lead decision of 2026-12-10 (design source = the design Artifact), the dialog-level errors use the existing Alert component (error callout of States.dc.html).
- 2026-12-10 (orchestrator): in_review -> done
