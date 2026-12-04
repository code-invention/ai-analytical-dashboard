# AIAD-300: Replace the client UUID field in the dashboard filter bar with an accessible client select

**Story:** AIAD-39 · **Requirement IDs:** REQ-027, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — UI only. It reads client names from `GET /api/clients`, which AIAD-182 adds (today the path is only in `docs/api/openapi.yaml`). No auth, payments, data migration, infrastructure or production config.
**Depends on:** AIAD-181 (filter bar, PR #186), AIAD-182 (`GET /api/clients`); AIAD-322 (added 2026-12-04: AIAD-322 restyles `FilterBar.tsx` first)
**Branch:** `feat/AIAD-300-client-filter-select` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-015 (`project/decisions/adr-015-wcag-reflow-exception.md`)
**Origin:** Sprint-2 review of 2026-12-03 (AIAD-181, PR #186).

## Goal
In the dashboard filter bar, the user picks one or more clients by name in an accessible select. This replaces the free-text field for comma-separated client UUIDs. The filter still sends the client IDs to `POST /api/query`, so every widget that supports the client dimension applies it (REQ-027).

## Context
- Today (after PR #186): `frontend/src/features/dashboards/FilterBar.tsx` has the input `filter-clients` for comma-separated UUIDs, a `UUID` regex check, the error `invalidClients` and the hint `clientsHint` (`frontend/src/features/dashboards/strings.ts`). It calls `onChange({ dateFrom, dateTo, clientIds })` with `DashboardFilters` from `frontend/src/features/dashboards/useDashboardQuery.ts`. Keep this interface.
- Client list: `GET /api/clients?q=` returns `[{ "id": "<uuid>", "name": "<string>" }]` (`docs/api/openapi.yaml`, path `/api/clients`; AIAD-182 implements it in `backend/src/aiad/api/clients.py`). Use `apiJson` from `frontend/src/api/client.ts` and a TanStack Query hook, like the hooks in `frontend/src/features/dashboards/api.ts`.
- Accessibility (REQ-076, WCAG 2.1 AA; `docs/architecture.md` §7, row REQ-076): use the shadcn/ui (Radix) primitives of the stack. If `frontend/src/components/ui/` has no suitable primitive yet, add the shadcn/ui component (for example Popover and Command for a combobox), or use a native `<select multiple>`. The control must have:
  - a visible label;
  - full keyboard use: open, type to search, arrow keys, Enter to pick, Escape to close, remove a picked client;
  - selected clients that a screen reader announces;
  - visible focus styles;
  - a usable layout at 200% zoom at the 1280 px minimum width (ADR-015).
- States: loading, an empty list ("No clients"), and an API error (text with `role="alert"`). The date filters still work when the client list fails.
- Files to change or add:
  - `frontend/src/features/dashboards/FilterBar.tsx`, `FilterBar.test.tsx`, `strings.ts`
  - `frontend/src/features/dashboards/api.ts` (a `useClients` hook)
  - `frontend/src/components/ui/<component>.tsx`, only if a new shadcn/ui primitive is necessary
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-027`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §7 NFRs) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR. Client names in tests are synthetic (for example "Synthetic Client A").
- MOCO scope is reduced (Management 2026-11-30): only users, absences and time entries. Do not add other MOCO data to fixtures or examples.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- List every new npm dependency (for example a shadcn/ui primitive's Radix or `cmdk` package) in the PR body with its version and licence.
- Keep `DashboardFilters` and the `onChange` contract of `FilterBar` unchanged.

## Out of scope
- Backend changes to `GET /api/clients` (AIAD-182).
- The Client 360 page.
- Saving the filter in the URL or per user. Note it as a comment on the item.

## Done when
- [ ] Given the client list from `GET /api/clients`, when I pick two clients by name and apply, then `onChange` receives their IDs in `clientIds`, and the widgets that support the client dimension apply them (REQ-027).
- [ ] Given only a keyboard, when I use the client select, then I can open it, search, pick, remove and apply clients, and the selected clients have accessible names (REQ-076).
- [ ] Given `GET /api/clients` fails, when the filter bar shows, then it shows an error text and the date filters still work.
- [ ] The free-text UUID field, its regex check and the strings `invalidClients` and `clientsHint` are removed.
- [ ] Tests: Vitest with Testing Library (`userEvent` keyboard) and a mocked `GET /api/clients`; names contain REQ-027 or REQ-076. Coverage >= 80% on changed lines. Every new test carries its requirement ID in the title, so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- FilterBar`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-300 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
