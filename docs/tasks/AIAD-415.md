# AIAD-415: Improve the Data sources cards: badge icon test, screen reader labels and a busy Try again

**Story:** AIAD-365 · **Requirement IDs:** REQ-088, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** not planned (rank 2913)
**Risk:** risk:low — Frontend text, markup and one optional component prop. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-410 (same `strings.ts` and test file)
**Branch:** `fix/AIAD-415-data-sources-card-a11y` off `development` · **Approx. changed lines:** 130 (tests included) · **Tokens:** ≈0.6M
**Planned:** 2026-12-08 (planner), from the PR #289 review (AIAD-202, head b019301), findings 3, 4 and 5.

## Goal
The badge test proves an icon inside each card badge. The screen reader labels of a card come from `strings.ts`, and a screen reader hears "Last sync" once. "Try again" shows a busy state while the page loads again.

## Context
- **Badge icon test.** `frontend/src/features/data-sources/data-sources.test.tsx` (about line 90) counts `svg[aria-hidden="true"]` on the whole page (at least 4). That count includes the sidebar icons, so it does not prove that each status badge has an icon (REQ-088: "a text label and an icon, not only a color"; REQ-076). Assert one icon inside the badge of each card (use `within(card)`; a role or a test ID on the badge is fine).
- **Screen reader labels.** `frontend/src/features/data-sources/SourceCard.tsx` (about lines 56-73) has the sr-only `<dt>` labels "Last sync", "Records" and "First import" as inline literals. Move them to `dataSourcesStrings` in `strings.ts`. The `<dd>` of the last sync shows `s.lastSync(time)` = "Last sync: <time>", so a screen reader hears "Last sync" twice. Make the pair read "Last sync" once. The visible text stays "Last sync: <time>" (board 10). For example: keep the sr-only `<dt>`, and mark the visible "Last sync: " prefix in the `<dd>` `aria-hidden`.
- **Busy "Try again".** `frontend/src/features/data-sources/DataSources.tsx` (about line 24): in TanStack Query v5, `isError` stays `true` during `refetch()`, so after "Try again" the error stays on screen with no feedback. While `connectors.isFetching`, disable the button and show that it is busy. `ErrorState` (`frontend/src/components/ui/error-state.tsx`, props `title`, `description`, `onRetry`, `retryLabel`) has no busy prop: add an optional `busy?: boolean` that disables the button and sets `aria-busy="true"` on it. Other callers do not change.
- Design: board 10 (template C) of https://claude.ai/artifact/K34L6AoAmeGeGj2UJEPXwc; design system https://claude.ai/artifact/7kAm8MGCYCuF18kU8MLb2U (Button disabled state, tokens only).
- File overlap: AIAD-373, AIAD-376 and AIAD-378 also change `features/data-sources/`. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-088`, `### REQ-076`.

## Constraints
- English, ASD-STE100. All copy in `strings.ts`. No new dependency.
- One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- The no-access text and the entity names: AIAD-410.
- The Firefox axe rule: AIAD-416.

## Done when
- [ ] Given the overview fixtures for each status, then the badge of each card holds one icon next to its text (REQ-088, REQ-076).
- [ ] Given a connected card with a last sync, then the accessible text of the card holds "Last sync" once, and the visible text is unchanged (REQ-076).
- [ ] No inline copy is left in `SourceCard.tsx`.
- [ ] Given the error state, when the user selects "Try again", then the button is disabled and busy until the request ends; given a second failure, then the button is active again (REQ-088).
- [ ] Screenshots in the PR body of the busy error state at 1280 px width and at 200% browser zoom, next to the board 10 crop, with a short list of the differences and why. No waiver.
- [ ] The route stays in the axe-core suite with 0 serious or critical violations (REQ-076).
- [ ] Tests carry their requirement ID in the title; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/components/ui`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-415 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
