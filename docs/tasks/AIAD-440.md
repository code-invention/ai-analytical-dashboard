# AIAD-440: Show an updating cue on dashboard widgets while a new result loads (keepPreviousData)

**Story:** AIAD-37 · **Requirement IDs:** REQ-076, REQ-024 · **Labels:** frontend, a11y · **Estimate:** S · **Sprint:** 3 (rank 3047)
**Risk:** risk:low — frontend only; no API, data or auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-192 (done)
**Branch:** `fix/AIAD-440-widget-updating-cue` off `development` · **Approx. changed lines:** 90 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Source: PR #326 review (APPROVE on e332a78c), finding 2.

## Goal
After a global filter change, each dashboard widget keeps its old result on screen, shows a visible "updating" cue and sets `aria-busy="true"` until the new result arrives. A screen reader user and a sighted user both know that the shown numbers are not current yet.

## Context
- Today: `useDashboardQuery` (`frontend/src/features/dashboards/useDashboardQuery.ts`, line 41) uses `placeholderData: keepPreviousData` (AIAD-192), so that a table keeps its own filter, grouping and page state (REQ-025). The route computes the widget status in `frontend/src/routes/dashboards/$id.tsx` (line 86): `'loading'` only when no result exists, else `'ready'`. During a refetch with an old result, the widget shows the old result as ready, with no cue.
- Files to change:
  - `frontend/src/routes/dashboards/$id.tsx`: pass `updating={data.isPlaceholderData}` (or `data.isFetching && Boolean(result)`) to `WidgetRenderer`. Keep `status` as it is.
  - `frontend/src/widgets/WidgetRenderer.tsx`: a new optional prop `updating?: boolean`. When true, set `aria-busy="true"` on the widget `section`, and show a small visible cue in the widget header (text "Updating…" with a spinner icon, or the existing loading style of the design system). Keep the old content visible: no skeleton, no layout shift.
  - The cue text: add it where the widget strings live (find the strings that `WidgetRenderer.tsx` imports; do not add raw text in the component).
  - Tests: `frontend/src/widgets/WidgetRenderer.test.tsx` (the prop sets `aria-busy` and shows the cue; without it, none) and `frontend/src/routes/dashboards/dashboard-filters.test.tsx` (a filter change with a slow second answer: the old value stays, `aria-busy="true"` and the cue show, then go away when the new result arrives). Update the snapshot in `frontend/src/widgets/__snapshots__/` only if the default render changes (it should not).
- Other hosts of `WidgetRenderer` (`features/chat/ChatWidget.tsx`, `features/client360/Client360View.tsx`) do not pass the prop and do not change.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-076`, `### REQ-024`. Design system: `docs/design/` (boards 05 and 06 for loading states).

## Constraints
- Keep `keepPreviousData` and the table state behaviour of REQ-025.
- The cue must not move the layout (no height change of the widget header) and must not use colour alone (REQ-076, WCAG 1.4.1).
- `aria-busy` only while the new result loads; never stuck after an error (then the error state of the widget shows, as today).
- Design system tokens only. Synthetic data only in tests (ADR-008).
- One PR into `development`, Conventional Commits, under 400 changed lines. No change to `useDashboardQuery.ts` unless a test proves it is needed.
- Do not change a Tech Lead merge path (the list in the `code-host` skill).

## Out of scope
- Server-side paging (AIAD-437, AIAD-438) and Export CSV (AIAD-436). They change the same route and hook: do not run them in one batch with this task.
- Loading cues on Client 360 and in the chat.

## Done when
- [ ] Given a widget with a result, when a global filter changes, then the widget has `aria-busy="true"` and a visible updating cue until the new result arrives, and the old result stays visible (REQ-076, REQ-024).
- [ ] Given the new result, then `aria-busy` is gone and the cue is gone; given a failed refetch, then the widget shows its error state and no cue.
- [ ] Tests carry `[REQ-076]` or `[REQ-024]` in their titles; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npx vitest run src/widgets/WidgetRenderer.test.tsx src/routes/dashboards/dashboard-filters.test.tsx`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-440 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
