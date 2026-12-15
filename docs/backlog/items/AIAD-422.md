---
key: AIAD-422
type: bug
title: "Data sources and Review clients: show Review clients only after a
  finished import, drop stale selections, announce texts once and close the test
  gaps"
status: done
parent: AIAD-358
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2919
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/406
---
Environment: dev; `development` at 1f74a57 (AIAD-376 merged in PR #304, AIAD-378 in PR #305, AIAD-410 in PR #297)

## Steps to reproduce
1. Connect TeamOS, but do not start the first import. Open the Data sources page.
2. Open the Review clients page. Clear one checkbox. Switch to another tab and back (the list refetches), while another Admin creates one of the selected clients.
3. Submit the selection with a screen reader on.
4. On the Data sources page, wait for the standard dashboards notice in the state `pending` or `created`, with a screen reader on.

## Expected / Actual
1. Expected: "Review clients (n)" shows only after a finished import (REQ-093, criterion 3). Actual: `frontend/src/features/data-sources/DataSources.tsx` (about line 14) shows it for any TeamOS or HubSpot source that is not `not_connected`.
2. Expected: "N selected" and the POST hold only records that the list shows. Actual: `chosen` in `ReviewClients.tsx` (about line 19) keeps IDs that a refetch removed. The count and the summary are too high. The backend reports those IDs as unchanged, so no data goes wrong.
3. Expected: the screen reader says the result once. Actual: the summary `<p role="status">` (about line 73) mounts with its text, and the toast says the same text. A screen reader can say it twice, or skip the summary.
4. Expected: the sentence is in the accessibility tree once. Actual: `StandardDashboardsNotice.tsx` puts it in the `sr-only` live region (about line 60) and in the visible info or success Alert.
5. Look-alike records of one group are not next to each other: the backend sorts by `casefold(name)`, but the group key ignores legal-form suffixes (`ReviewClients.tsx`, about line 113).
6. `frontend/src/features/data-sources/strings.ts` (about line 28): `entityNames[entity]` also finds keys from `Object.prototype`, so an entity key `constructor` shows "1 undefined".
7. `docs/design/screens/aiad-410/README.md`: the "Files:" line does not list `aiad-202-non-admin-1280.png`.
8. Test gaps: no test covers a failed "Try again" POST of the import (`SourceCard.tsx`, about line 86: the `retryFailed` alert is never rendered in a test). The poll test in `data-sources.test.tsx` (about line 360) does not prove that the poll stops after `created`, or that it waits 15 seconds.

Fix direction:
- Show the review link and run the review query only when `firstImport.state === 'succeeded'` (or `lastSuccessAt != null`).
- Intersect `chosen` with the IDs of the current `records`.
- Keep one mounted live region for the summary, or drop `role="status"` from it.
- `aria-hidden="true"` on the visible info and success Alert of the notice.
- Sort the review rows by `group`, then by name.
- `Object.hasOwn(entityNames, entity)`, with a test.
- Correct the README line.
- Tests: `[REQ-093]` a sync POST that answers 409 or 500 shows the alert; `[REQ-094]` after `created`, 15 more seconds give no new GET call.

Severity: minor

Linked story: AIAD-358, requirements: REQ-093, REQ-094, REQ-088, REQ-076

Risk: risk:low (frontend only, existing endpoints) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #304 review, round 2 findings 2, 3, 4, 5 and 6; PR #305 review, round 2 finding 4, round 4 finding 3 and round 5 findings 1 and 3; PR #297 review, round 1 findings 2 and 3. Finding 1 of PR #304 round 2 is the question AIAD-426.

Planning (2026-12-09): brief `docs/tasks/AIAD-422.md` · ≈220 lines · ≈1.0M tokens. The Clients empty-state link (AIAD-426) stays out of scope. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `frontend/src/features/data-sources/DataSources.tsx`, `ReviewClients.tsx`, `StandardDashboardsNotice.tsx`, `strings.ts`.
- `frontend/src/features/data-sources/data-sources.test.tsx`, `review-clients.test.tsx`.
- `docs/design/screens/aiad-410/README.md`.

## Dependencies
- AIAD-374 (PR #315 changes `DataSources.tsx`)
- AIAD-419 (the toast mount moves to the shell)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-10 (frontend-engineer): backlog -> in_progress
- 2026-12-10 (frontend-engineer): Decisions: (1) Review link and query use firstImport.state succeeded OR lastSuccessAt != null, as the brief says. (2) Review rows: groups keep the order of their first record (the API order), members sort by name inside a group; a plain sort by group key would reorder groups by an opaque key. (3) aria-hidden only on the success and waiting Alerts; the Create now Alert holds a button and stays exposed, so its sentence still shows in the live region and the title. (4) The new review-link tests and the sync 409/500 test sit in review-clients.test.tsx, which already has the review API mock; poll and strings tests sit in data-sources.test.tsx. (5) The E2E spec comment about AIAD-422 now states the new rule; no E2E logic changed.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on 58f65e5a (PR #406, review 2). Orchestrator fix of a CI failure: e2e/screens/aiad-376.spec.ts looked for the result in a status role, which this task removes on purpose (one announcement via the shell toast); the spec now reads the Notifications toast group. Engineer decisions are in the comment above (group order, Create now alert not aria-hidden, test placement).
- 2026-12-10 (orchestrator): in_review -> done
