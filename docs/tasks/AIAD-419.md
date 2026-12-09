# AIAD-419: Mount one ToastProvider in the app shell instead of one per screen

**Story:** AIAD-88 · **Requirement IDs:** REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2916)
**Risk:** risk:low — shared UI and tests; no data path, no API change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-405 is done)
**Branch:** `refactor/AIAD-419-shell-toast-provider` off `development` · **Approx. changed lines:** 200 (most of it in tests) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Item: `docs/backlog/items/AIAD-419.md`.

## Goal
One `ToastProvider` in the signed-in app shell serves every screen. A toast stays visible after a route change. No screen mounts its own provider. The two toast live regions have an accessible name, so a page alert and the toast region are easy to tell apart.

## Context
- Why: `frontend/src/features/mapping/ClientMapping.tsx` (lines 32-34) and `frontend/src/features/data-sources/ReviewClients.tsx` (lines 153-158) each mount a local `ToastProvider`. A toast that a screen shows just before a navigation disappears with the screen. The shared mount was not done in sprint 2 because the provider's empty `role="status"` and `role="alert"` regions (`frontend/src/components/ui/toast.tsx`, lines 59 and 66) make every unnamed `getByRole('alert')` or `getByRole('status')` find more than one element.
- Files to change:
  - `frontend/src/routes/__root.tsx`: wrap the content of `Shell` (lines 9-29) in `ToastProvider`. The provider must also cover `Gate`, so it sits inside `Shell` around `children`.
  - `frontend/src/components/ui/toast.tsx`: give the two regions a name, for example `aria-label={strings.toastRegionStatus}` and `aria-label={strings.toastRegionAlert}` ("Notifications" and "Alerts"), with the strings in `frontend/src/strings.ts`. Keep both regions mounted all the time (WCAG 4.1.3). Keep `useToast` throwing outside a provider.
  - `frontend/src/features/mapping/ClientMapping.tsx`, `frontend/src/features/data-sources/ReviewClients.tsx`: remove the local providers and the comment at `ReviewClients.tsx` line 153.
  - `frontend/src/components/ui/dialog.tsx` line 17: the comment says that the toast region is not in the top layer. Keep it true: a dialog flow shows its errors inline.
  - Tests that render the whole router (`makeRouter`) and query an unnamed alert or status (counted on 2026-12-09): `frontend/src/features/client360/client360.test.tsx` (5), `frontend/src/features/client360/clients-list.test.tsx` (1), `frontend/src/features/dashboards/personal-dashboards.test.tsx` (5), `frontend/src/features/data-sources/data-sources.test.tsx` (3), `frontend/src/features/data-sources/sync-import.test.tsx` (4), `frontend/src/features/home/home.test.tsx` (1), `frontend/src/features/metrics/metrics.test.tsx` (3), `frontend/src/routes/auth.test.tsx` (3), `frontend/src/routes/shell.test.tsx` (2). Scope each query to the page (`within(screen.getByRole('main'))`) or exclude the toast regions by name. Tests that render one component without the router need no change. Also check `frontend/src/features/mapping/mapping.test.tsx` and `frontend/src/features/data-sources/review-clients.test.tsx`.
  - `frontend/src/components/ui/overlays.test.tsx`: a test for the region names.
- File overlap: almost every sprint-3 frontend task changes one of these test files (AIAD-418, 420, 421, 422, 423, 425, 433). Run this task in a batch with no other frontend task, and early: AIAD-422 depends on it. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Board: `docs/design/boards/05-components.png` to `05-components-3.png` (toast). Use the semantic tokens only; the toast looks the same as today. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 4.1.3 (status messages). The regions do not add a heading and do not change the heading order. axe in Chromium (AIAD-416).
- No new dependency. Copy in `frontend/src/strings.ts`, English, ASD-STE100.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- New toasts on screens that have none today.
- The create-error message of the client mapping screen (AIAD-420) and the double announcement of the Review clients summary (AIAD-422).

## Done when
- [ ] Given a create on the client mapping screen, when it succeeds, then the toast shows from the shell provider (REQ-076).
- [ ] Given the Review clients page, when the Admin submits and then goes back to Data sources, then the toast stays until it times out (a router test).
- [ ] Given any page, then the DOM holds exactly one toast status region and one toast alert region, each with its name.
- [ ] axe finds 0 serious or critical issues on the pages of `frontend/e2e/a11y.spec.ts`, and the heading order does not change (REQ-076).
- [ ] No source file mounts `ToastProvider` except `__root.tsx` and tests (`grep -rn "<ToastProvider" frontend/src --include=*.tsx`).
- [ ] Tests carry their requirement ID in the title (`[REQ-076]`); coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-419 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
