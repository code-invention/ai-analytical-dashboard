---
key: AIAD-313
type: task
title: "Build the app shell from the design boards: sidebar, top bar with
  breadcrumbs and account menu, page container and page header"
status: done
parent: AIAD-95
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: M
rank: 2101
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/213
---
## Goal
Every page sits in the Code Invention app shell: a 256 px sidebar with the product mark, the tenant switch and the primary navigation, a 56 px top bar with breadcrumbs, the freshness indicator and an account menu, and a content area (max 1440 px, padding `space-8`) that starts with a shared page header. Today the app has a plain top nav with text links.

Brief: [docs/tasks/AIAD-313.md](../../tasks/AIAD-313.md) · Requirements: REQ-083, REQ-076, REQ-013 · Sprint: 2 · Branch: `feat/AIAD-313-app-shell`

## Areas likely touched
- `frontend/src/routes/__root.tsx`; new `frontend/src/components/shell/AppSidebar.tsx`, `TopBar.tsx`, `PageHeader.tsx`, `Breadcrumbs.tsx`, `nav.ts`; new `frontend/src/components/ui/menu.tsx` (a small accessible menu button: Esc closes, arrow keys move, focus returns to the trigger); `frontend/src/components/TenantSwitch.tsx`, `SignOutButton.tsx`, `FreshnessIndicator.tsx` (style only); `frontend/src/strings.ts` (shell strings only); `frontend/src/routes/shell.test.tsx`; `frontend/e2e/shell.spec.ts`; new `frontend/e2e/support/screens.ts` (shared helper: `saveScreens(page, name)` saves PNGs at 1280×800 and 1536×900 to `test-results/screens/`, and `checkAxe(page)`); new `frontend/e2e/screens/aiad-313.spec.ts`; `frontend/package.json` (+ lock) for `lucide-react`.

## Acceptance checks
- Given a signed-in Management user, when any page opens at 1280 px, then the sidebar shows the product mark, the active tenant, the five nav items with icons, and the current item has `aria-current="page"` and the brand-subtle style (REQ-083).
- Given the top bar, when the user opens the account menu by keyboard (Enter, arrow keys, Esc), then it shows the user name, the role and "Sign out"; "Sign out" runs the existing logout flow; Esc returns focus to the trigger (REQ-076).
- Given a user with two tenants, when they pick the other tenant in the sidebar, then the existing tenant switch call runs and the page reloads the data of that tenant (same behaviour as today).
- Given a Management or Admin user, when the top bar shows, then the freshness indicator is in it; for other roles it is absent (REQ-013, same rule as today).
- Given the skip link, when the user presses Tab on page load, then "Skip to main content" is focused first and moves focus to `#main` (existing test kept).

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
- 2026-12-04 (planner): Tech Lead answers recorded in the brief (board screenshots, reflow at 1280 and 1536 px only, risk stays medium; docs/plan.md §13)
