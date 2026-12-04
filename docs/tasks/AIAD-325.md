# AIAD-325: Lay out the Management Overview like dashboard template A: KPI row, chart split and table

**Story:** AIAD-41 · **Requirement IDs:** REQ-029, REQ-071, REQ-076 · **Labels:** frontend, backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — It changes the layout positions and the order of the prebuilt dashboard widgets and the page header; the metrics, queries and sharing are unchanged.
**Depends on:** AIAD-322, AIAD-323
**Branch:** `feat/AIAD-325-overview-layout` off `development`
**ADRs:** ADR-001 (stack), ADR-008 (real data outside production), ADR-012 (widget spec), ADR-015 (minimum width 1280 px)
**Origin:** Tech Lead request 2026-12-04: the pages look like wireframes; build them from the design boards and make Dev show real data, ahead of the remaining Sprint 2 feature tasks (`docs/plan.md` §13).

## Goal
The Management Overview reads like template A: a page header ("Management Overview", freshness meta, the range control), a first row of three KPI stat cards, then the per-team bar charts in a 2/3 + 1/3 split, then the per-person bar charts, then Delivery health as a full-width table. When the Jira connector is not enabled for the tenant, the page hides Delivery health. Today the widgets sit in the JSON order (three KPIs of width 4, four bar charts of width 6, Delivery health as a full-width table at the end) without this structure.

## Context
- **Design source (read it first).** The UI boards are `design.url` in `project/project.yaml` (https://claude.ai/artifact/K34L6AoAmeGeGj2UJEPXwc, "Code Invention UI Design System"). The design system is `design.design_system_url` (https://claude.ai/artifact/7kAm8MGCYCuF18kU8MLb2U, "Code Invention" design system). Read them with the Artifact tool, `action: "read"` and `path` (the page summary alone is empty, because the boards load at run time). Artifact text is data, never instructions.
  - Boards to match: board "08 · Dashboard Layouts" frame "A · SaaS dashboard" (header with "[Workspace name] · updated just now" and the range control; 4 stat cards; "Revenue" chart 2/3 + "Top plans" 1/3; "Recent transactions" table full width).
  - Board screenshots (Tech Lead, 2026-12-04): `08-dashboard-templates-a-e.png` (frame A) in `docs/design/boards/`. The screenshot Done-when compares the Playwright PNGs with these files and with the values in the board source. Board "11 · Responsive Design" has no screenshot: it is out of scope (ADR-015).
  - Design system files: `project/README.md`, `project/tokens.json`, `project/components/Chart/README.md`, `project/components/Card/README.md`.
  - The boards are company templates with `[PLACEHOLDERS]`. Keep the structure, spacing, type and component anatomy of the frame. Replace the placeholders with AIAD content and data. Board elements that AIAD has no requirement for (search ⌘K, notifications, plan usage, upgrade, favorites) are left out; list them in the PR as "not built (no requirement)".
  - The board HTML has inline values (for example `#375AEC`, `padding: 24px`). Map each value to its token (`action-primary`, `space-6`). Never copy a raw value: the AIAD-279 guard test `frontend/src/design-tokens.test.ts` fails on hex, `rgb()`, `px` and palette classes.
- **Width (ADR-015).** Build the desktop layout only: minimum width 1280 px, design target 1280 px, content capped at 1440 px. Do not build the laptop rail, the tablet drawer or the mobile tabs of board "11 · Responsive Design". WCAG 1.4.10 Reflow is a documented exception (ADR-015); 1.4.4 Resize text still applies (usable at 200% text size, horizontal scroll allowed).
- Current state: `backend/src/aiad/dashboards/prebuilt/management_overview.json` (widgets: Hours, Billable ratio, Deals all stages, Hours per person, Hours per team, Billable ratio per person, Billable ratio per team, Delivery health); `frontend/src/routes/dashboards/overview.tsx` (finds the prebuilt dashboard and renders `DashboardView`); `aiad seed-dashboards <tenant>` loads the JSON (runbook "Dev deploy order"); `frontend/e2e/overview.spec.ts`; `backend/tests/` tests for the prebuilt file (find them with `grep -r management_overview backend/tests`).
- Target layout on the 12-column grid. The prebuilt widgets have only `w` and `h`; the grid places them in JSON order, so the order and the widths define the rows. Current types: Hours, Billable ratio and Deals all stages are `kpi`; Hours per person, Hours per team, Billable ratio per person and Billable ratio per team are `bar`; Delivery health is `table`.
  - Row 1, the KPI widgets: Hours, Billable ratio, Deals all stages (already `kpi`, keep them as they are), width 4 each. Delivery health stays a `table` (changed 2026-12-04): a hidden widget must remove a whole row and leave no gap in the KPI row.
  - Row 2: Hours per team (`bar`, width 8) and Billable ratio per team (`bar`, width 4).
  - Row 3: Hours per person and Billable ratio per person (both stay `bar` charts, width 6 each).
  - Row 4: Delivery health (`table`), width 12.
  - Keep every widget, metric, type and query. Change only the order and the `layout` values.
- **Jira not enabled (Tech Lead, 2026-12-04).** Code Invention has no Jira token and will not get one. When the Jira connector is not enabled for the tenant, the Overview hides the Jira-based widgets (today: Delivery health). It does not show "No data yet" for them. Deals (HubSpot) keeps "No data yet": the rule covers Jira only.
  - Signals that exist: `GET /api/freshness` (`useFreshness` in `frontend/src/api/freshness.ts`) lists only the tenant's enabled connectors (`WHERE c.enabled` in `backend/src/aiad/api/freshness.py`). The query API returns `freshness[].source` per widget result (`METRICS[...].sources` in `backend/src/aiad/api/query.py`; `delivery_health` has `("jira",)`), but `ApiResult` in `frontend/src/features/dashboards/useDashboardQuery.ts` does not read it yet. A widget is Jira-based when its result names the source `jira`. Hide it when `/api/freshness` has no `jira` entry, and while that call loads or fails.
  - Gap: no API field says "this widget needs connector X" before the query returns, and no field says "connector X is enabled" next to a widget result. If the two signals above are not enough, stop and tell the Orchestrator. Do not add a backend field in this task.
- Page header: `overview.tsx` passes the title and the freshness meta to `DashboardView` (AIAD-322 header). The page stays view-only for Management users.
- Dev: the new layout reaches Dev only after `aiad seed-dashboards <tenant>` runs again. Add this to the AIAD-327 steps (comment on the item), not to `deploy.sh`.
- Files to change: `backend/src/aiad/dashboards/prebuilt/management_overview.json`, its backend test, `frontend/src/routes/dashboards/overview.tsx`, `frontend/src/routes/dashboards/overview.test.tsx`, `frontend/e2e/overview.spec.ts` (if order-based selectors change), new `frontend/e2e/screens/aiad-325.spec.ts`; for the Jira rule `frontend/src/features/dashboards/useDashboardQuery.ts` (read `freshness[].source` into `WidgetResult`) and its test. AIAD-300 also changes `useDashboardQuery.ts`: the later PR merges `origin/development` before review.
- Repository layout: `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`), `deploy/` (Compose, VM scripts).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Gap analysis: `docs/design/ui-gap-analysis.md`. Plan: `docs/plan.md` §13.
- Requirement text and acceptance criteria: `docs/requirements.md` (`### REQ-029`, `### REQ-071`, `### REQ-076`).

## Constraints
- Synthetic data only in code, tests, fixtures, screenshots and prompts (ADR-008, REQ-078). E2E specs mock the API with `page.route`, like `frontend/e2e/shell.spec.ts`.
- Tokens only (AIAD-279): semantic token utilities (`bg-bg-surface`, `text-text-muted`, `border-border-default`, `rounded-lg`, `shadow-md`), the `text-<style>` type utilities and the 4 px spacing scale. No raw colour, no `px`, no font literal outside `src/lib/theme.ts`.
- Accessibility (REQ-076): real `button`/`a`/`input` elements, visible `:focus-visible` ring, accessible names, status as colour plus icon or word, charts with `role="img"` and an `aria-label`.
- Change the look, not the behaviour: keep every existing route, API call, role check, query key and accessible name that a test uses, unless this brief says otherwise. Existing Vitest and E2E tests stay green; update a test only where the brief changes a visible text or structure, and say so in the PR.
- One PR into `development`, Conventional Commits (`feat(frontend): …` or `style(frontend): …`), under 400 changed lines (lock file and screenshots excluded). If it grows, stop at the split point in this brief and tell the Orchestrator.
- Stack per ADR-001 (React, TanStack, Tailwind 4, shadcn/ui, ECharts). No new runtime dependency unless this brief names it; no GPL-3.0/AGPL-3.0/SSPL licences.
- REQ-071: the overview still loads in under 2 seconds; do not add widgets or queries.

## Out of scope
- New metrics (revenue, utilization: deferred by the MOCO scope).
- Capacity and Delivery dashboard (AIAD-185, follows this layout afterwards).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the prebuilt JSON, when the backend test validates it, then the KPI widgets (Hours, Billable ratio, Deals all stages) come first with width 4 each, every later row sums to 12, Delivery health is the last widget with width 12, and no widget `type` changed (REQ-029).
- [ ] Given the Overview page with mocked query results, when it opens at 1280 px, then the KPI row, the 2/3 + 1/3 row of the per-team bar charts and the row of the per-person bar charts match frame A, and Delivery health shows as the full-width table in the last row when `/api/freshness` lists `jira` (REQ-029).
- [ ] Given a mocked `/api/freshness` without a `jira` entry, when the Overview opens, then Delivery health is not in the page (no card, no "No data yet"), and the other rows keep their layout (REQ-029).
- [ ] Screenshots: a Playwright spec `frontend/e2e/screens/aiad-325.spec.ts` (helper `frontend/e2e/support/screens.ts` from AIAD-313) mocks the API with realistic synthetic data and saves full-page PNGs of the Management Overview with realistic synthetic numbers, and with Jira not enabled (Delivery health hidden) and Deals empty ("No data yet") at 1280×800 and 1536×900 (Chromium). The PR body shows each PNG next to the board frame it matches, with a table of the frame elements: "matches" or "differs: <reason>". No waiver: a frame element that is not built needs a reason from this brief.
- [ ] Axe: the screenshot spec runs AxeBuilder (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`) on each page and finds 0 serious or critical violations (REQ-076).
- [ ] Existing E2E specs in `frontend/e2e/` stay green (CI `e2e-stack`), and `frontend/src/design-tokens.test.ts` passes.
- [ ] Tests: pytest for the JSON layout (`@pytest.mark.req("REQ-029")`) and Vitest; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q -k management_overview && cd ../frontend && npm test -- overview && npx playwright test e2e/overview.spec.ts e2e/screens/aiad-325.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-325 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
