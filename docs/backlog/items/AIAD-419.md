---
key: AIAD-419
type: task
title: Mount one ToastProvider in the app shell instead of one per screen
status: done
parent: AIAD-88
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2916
pr: "402"
---
## Goal
One `ToastProvider` in the app shell serves every screen. A toast stays visible after a route change. No screen mounts its own provider.

Today `ClientMapping.tsx` (AIAD-402) and `ReviewClients.tsx` (AIAD-376) each mount a local `ToastProvider` (`frontend/src/components/ui/toast.tsx`). Each new screen with a toast adds one more. A toast that a screen shows just before a navigation disappears with the screen. The PR #304 body says why the mount is local: a shared mount adds an empty `role="alert"` and `role="status"` region to every page, and tests that use `getByRole('alert')` then find two alerts. PR #302 changed its tests from `findByRole('alert')` to `findByText` for the same reason (see AIAD-420).

Requirements: REQ-076 · Risk: risk:low (shared UI, no data path) · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #302 review, round 2 ("Toast: `ToastProvider` is mounted only in `ClientMapping`"); PR #304 body ("A shared mount is a follow-up"); main-session finding 4.

Planning (2026-12-09): brief `docs/tasks/AIAD-419.md` · ≈200 lines · ≈1.0M tokens. Estimate S → M: 27 unnamed alert or status queries in 9 router-based test files must change (counted 2026-12-09). Run it in a batch with no other frontend task.

## Areas likely touched
- `frontend/src/routes/__root.tsx` or the app shell layout: mount `ToastProvider` once, inside the signed-in shell.
- `frontend/src/features/mapping/ClientMapping.tsx`, `frontend/src/features/data-sources/ReviewClients.tsx`: remove the local providers.
- `frontend/src/components/ui/toast.tsx`: keep both live regions mounted. Give them a label (for example `aria-label="Notifications"`) so that tests and screen readers can tell them from a page alert.
- Tests that render the whole router and query an unnamed alert or status: `client360.test.tsx`, `clients-list.test.tsx`, `personal-dashboards.test.tsx`, `data-sources.test.tsx`, `sync-import.test.tsx`, `home.test.tsx`, `metrics.test.tsx`, `routes/auth.test.tsx`, `routes/shell.test.tsx`; scope them to the page or exclude the toast regions by name.
- `frontend/src/strings.ts` (the region names), `frontend/src/components/ui/overlays.test.tsx`.

## Acceptance checks
- Given a create on the client mapping screen, when it succeeds, then the toast shows from the shell provider (REQ-076).
- Given the Review clients page, when the Admin submits and then goes back to Data sources, then the toast stays until it times out.
- Given any page, then axe finds 0 serious or critical issues, and the toast regions do not change the page heading order (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/mapping src/features/data-sources src/components/ui`

## Dependencies
- AIAD-405 (PR #313 changes `ClientMapping.tsx`)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-10 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): Design check: compared the toast with the design Artifact files project/Components.dc.html (Notifications and toasts card) and project/ds/code-invention/tokens.json. Matches: dark inverse background, white text, 8px radius, 20px round status icon (success green, error red), role=status and role=alert. Differences, not restyled here: the code gap between icon and text is 12px (design 10px); the code toast has a close button that the design card does not show (kept for keyboard users); the design cards use no region name, this task adds the names Notifications and Alerts. The brief listed 2 local providers; the code held 6 (ClientMapping, ReviewClients, PeopleMapping, ProjectMapping, ExcludedPages, AiCaps). All 6 are removed.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (frontend-engineer): Decision reversed after review (PR #402): the two toast containers are always mounted with role=group and aria-live (polite for status toasts, assertive for error toasts). A single toast has no role=alert or role=status, so it is announced once. The brief requires always-mounted live regions (WCAG 4.1.3). The round 1 CI fix stays: no empty role=alert container. E2E specs now find toasts in the Notifications group.
- 2026-12-10 (orchestrator): Bot review APPROVE on d56840ec (PR #402, review 3). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) six local ToastProviders removed (the brief named two); (2) the toast containers are always-mounted role=group live regions (aria-live polite for Notifications, assertive for Alerts) and a single toast has no role, so each toast is announced once (reversed after review round 2). Design Artifact differences not restyled: gap 12px in code vs 10px in the design; the close button is not in the design card. PR body corrected to the final design (review finding 1).
- 2026-12-10 (orchestrator): in_review -> done
