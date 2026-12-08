# AIAD-410: Show an Admin-only no-access text and correct record names on the Data sources page

**Story:** AIAD-364 (also AIAD-365) · **Requirement IDs:** REQ-087, REQ-088, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2 (rank 319.5)
**Risk:** risk:low — Text and one component prop. The client-side guard only controls what the user sees; the API keeps its 403 for a non-Admin (REQ-087). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-410-data-sources-texts` off `development` · **Approx. changed lines:** 150 (tests included) · **Tokens:** ≈0.6M
**Planned:** 2026-12-08 (planner), from the PR #289 review (AIAD-202, head b019301, findings 1 and 2). Bug details: `docs/backlog/items/AIAD-410.md`.

## Goal
A non-Admin who opens an Admin-only page sees a true text: the page is for Admins only. The page shows no sign-in link. Each Data sources card names every entity type in correct English, with the singular for one record.

## Context
- Why (no-access text): `frontend/src/routes/admin/data-sources.tsx` shows the shared `NoAccessPage`. Its text says that the account is in no AIAD group and asks the user to sign in again. A Management-only user is in a group, so the text is false, and a new sign-in changes nothing. `frontend/src/routes/admin/mapping/clients.tsx` shows its own text (`mappingStrings.adminOnly` and `adminOnlyBody`, with `PageHeader` and `ErrorState`). Use one shared component for both routes.
- Why (counts): `dataSourcesStrings.counts` in `frontend/src/features/data-sources/strings.ts` adds "s" to an unknown entity key, and it never uses the singular. The result is "deal companys" and "1 people".
- Files:
  - `frontend/src/components/NoAccessPage.tsx`: add the optional props `title?: string`, `description?: string` and `showSignIn?: boolean` (default `true`). Without props the page is the same as today; `routes/no-access.tsx` and `routes/__root.tsx` keep using it unchanged.
  - `frontend/src/strings.ts`: add `adminOnlyTitle: 'Only Admins can open this page.'` and `adminOnlyBody: 'Your account does not have the Admin role. Ask an Admin of your workspace for help.'`
  - `frontend/src/routes/admin/data-sources.tsx` and `frontend/src/routes/admin/mapping/clients.tsx`: both render `<NoAccessPage title={strings.adminOnlyTitle} description={strings.adminOnlyBody} showSignIn={false} />` for a non-Admin. Remove `adminOnly` and `adminOnlyBody` from `frontend/src/features/mapping/strings.ts` when no code uses them.
  - `frontend/src/features/data-sources/strings.ts`: replace `entityNames` with one `[singular, plural]` pair per entity key. Choose the form with `new Intl.PluralRules('en-US').select(n)` (`one` → singular, otherwise plural). For an unknown key, show the key with spaces in place of underscores and add nothing.
- Entity keys that the backend counts (`raw.record.entity`, through `core.admin_source_counts()`, migration `0040`), with the names to use:

  | Key | Singular | Plural |
  | --- | --- | --- |
  | `time_entry` | time entry | time entries |
  | `user` | person | people |
  | `absence` | absence | absences |
  | `project` | project | projects |
  | `customer` | customer | customers |
  | `issue` | issue | issues |
  | `issue_status_change` | issue status change | issue status changes |
  | `sprint` | sprint | sprints |
  | `company` | company | companies |
  | `deal` | deal | deals |
  | `deal_company` | deal-company link | deal-company links |
  | `contact` | contact | contacts |
  | `owner` | owner | owners |
  | `client` | client | clients |
  | `document` | document | documents |
  | `employment` | employment record | employment records |
  | `planned_billing` | planned billing item | planned billing items |
  | `invoice` | invoice | invoices |
  | `cost_rate` | cost rate | cost rates |

  The planner shows every key and hides none: REQ-088 asks for "the number of records that AIAD holds per entity type".
- Tests: `frontend/src/features/data-sources/data-sources.test.tsx` (the REQ-087 guard test at about line 68 asserts the old text; change it) and `frontend/src/features/mapping/mapping.test.tsx` (the non-Admin test at about line 152 asserts "Only Admins can map clients."; change it). `frontend/e2e/a11y.spec.ts` scans both routes as an Admin only (lines 23-24), so it needs no change.
- Design: the no-access state keeps the `PageHeader` pattern of the current screenshots `docs/design/screens/aiad-202/non-admin-1280.png` and `non-admin-200pct.png` (board 10, template C). Design system: https://claude.ai/artifact/7kAm8MGCYCuF18kU8MLb2U (tokens only, no raw colours).
- File overlap: AIAD-373, AIAD-376, AIAD-378 and AIAD-402 also change `routes/admin/data-sources.tsx` or `features/data-sources/`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-087`, `### REQ-088`, `### REQ-076`.

## Constraints
- English, ASD-STE100. All copy in `strings.ts` files. No new dependency (`Intl.PluralRules` is built in).
- One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- The badge icon test, the screen reader labels of the card and the busy "Try again": AIAD-415.
- Any backend change; hiding entity types.

## Done when
- [ ] Given a Management-only user, when the user opens `/admin/data-sources` or `/admin/mapping/clients`, then the page shows "Only Admins can open this page." and the body text, and no sign-in link (REQ-087).
- [ ] Given a user who is in no AIAD group, then `/no-access` shows the current text and the sign-in link, as before.
- [ ] Given each key of the table with a count of 1 and of 2, then the card shows the singular and the plural of the table (REQ-088). Given an unknown key `foo_bar` with 3, then the card shows "3 foo bar".
- [ ] Screenshots in the PR body of the no-access state and of a card with the new names, at 1280 px width and at 200% browser zoom, saved in `docs/design/screens/aiad-410/`, next to the board 10 crop and the AIAD-202 screenshots, with a short list of the differences and why. No waiver.
- [ ] Both routes are in the axe-core suite already; 0 serious or critical violations (REQ-076).
- [ ] Tests carry their requirement ID in the title (for example `[REQ-087]`); coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/features/mapping src/components`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-410 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
