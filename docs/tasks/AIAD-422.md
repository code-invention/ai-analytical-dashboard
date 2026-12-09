# AIAD-422: Data sources and Review clients: Review clients only after a finished import, no stale selections, one announcement, and the test gaps

**Story:** AIAD-358 · **Requirement IDs:** REQ-093, REQ-094, REQ-088, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2919)
**Risk:** risk:low — frontend only, existing endpoints; the backend already ignores stale IDs. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-419 (the toast mount moves to the shell; this task removes a double announcement next to the toast)
**Branch:** `fix/AIAD-422-data-sources-review-gaps` off `development` · **Approx. changed lines:** 220 (tests included) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-422.md`.

## Goal
"Review clients (n)" shows only after a finished import. The Review clients page counts and sends only the records that it shows. A screen reader says each result once. Look-alike records stand next to each other. Unknown entity keys never show "undefined".

## Context
- Files to change:
  - `frontend/src/features/data-sources/DataSources.tsx` line 28: `reviewable` is true for any TeamOS or HubSpot source that is not `not_connected`. Make it true only when `connector.firstImport.state === 'succeeded'` or `connector.lastSuccessAt != null` (`Connector` in `frontend/src/features/data-sources/api.ts`, lines 8-25). The review query (line 29) runs only when `reviewable`.
  - `frontend/src/features/data-sources/ReviewClients.tsx`:
    - Line 23: intersect `chosen` with the `sourceId`s of the current `records`, for the count, the summary and the POST.
    - Line 73: the summary `<p role="status">` mounts with its text and the toast says the same. Keep the summary as plain text (no live role); the shell toast (AIAD-419) announces the result.
    - About line 113: sort the rows by `group`, then by name, so that the members of one look-alike group stand together.
  - `frontend/src/features/data-sources/StandardDashboardsNotice.tsx`: the sentence is in the `sr-only` live region (line 60) and in the visible Alert (lines 39 and 54). Add `aria-hidden="true"` to the visible info and success Alerts, not to the failed Alert (it has its own alert role and the "Try again" button).
  - `frontend/src/features/data-sources/strings.ts` line 28: `Object.hasOwn(entityNames, entity) ? entityNames[entity] : undefined`.
  - `docs/design/screens/aiad-410/README.md`: add `aiad-202-non-admin-1280.png` to the "Files:" line.
  - Tests: `frontend/src/features/data-sources/data-sources.test.tsx` (`[REQ-093]` no review link before a finished import; `[REQ-093]` a sync POST that answers 409 or 500 shows the `retryFailed` alert of `SourceCard.tsx` (about line 86); `[REQ-094]` after `created`, 15 more seconds give no new GET (fake timers; the poll test is at about line 360)); `frontend/src/features/data-sources/review-clients.test.tsx` (stale IDs after a refetch; the sort; one status text); a strings test for `constructor`.
- File overlap: AIAD-382, AIAD-387 and AIAD-388 change `DataSources.tsx`; AIAD-382, 419, 423 and 433 change `data-sources.test.tsx` or `StandardDashboardsNotice.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-093`, `### REQ-094`, `### REQ-088`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/10-admin-documents-c-d.png` (template C), `docs/design/boards/05-components.png` to `05-components-3.png` (card, alert, checkbox), `docs/design/boards/06-interaction-states.png`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a), WCAG 4.1.3. Minimum width 1280 px (ADR-015). axe in Chromium (AIAD-416).
- All copy in the `strings.ts` files of `frontend/src/features/data-sources/`, English, ASD-STE100. No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The link target of the Admin empty state on the Clients page: AIAD-426 waits for the Tech Lead. Do not change `frontend/src/routes/clients/index.tsx`.
- The "none" state of the standard dashboards with a "Create now" action (AIAD-433).
- Any backend change.

## Done when
- [ ] Given a connected TeamOS source with no finished import, then the card shows no "Review clients" link and the page makes no review call; given a finished import, then the link shows with the count (REQ-093).
- [ ] Given a selection and a refetch that removes one selected record, then "N selected" and the POST hold only the records that the list shows (REQ-093).
- [ ] Given a submit, then the result text is in the accessibility tree once as a live announcement (the toast), and the summary stays as text (REQ-076).
- [ ] Given the notice in `pending` or `created`, then its sentence is in the accessibility tree once (REQ-094, REQ-076).
- [ ] Given a look-alike group whose names sort apart, then its rows stand together (REQ-093).
- [ ] Given an entity key `constructor`, then the card shows "1 constructor", not "1 undefined" (REQ-088).
- [ ] The two test gaps of the item have tests.
- [ ] axe: 0 serious or critical violations on `/admin/data-sources` and the Review clients page.
- [ ] Tests carry their requirement ID in the title; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-422 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
