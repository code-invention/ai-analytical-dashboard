---
key: AIAD-410
type: bug
title: Show an Admin-only no-access text and correct record names on the Data
  sources page
status: done
parent: AIAD-364
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 319.5
---
Environment: dev; commit ea5d28f (AIAD-202 merged in PR #289)

## Steps to reproduce
1. Sign in as a user with the Management role and without the Admin role.
2. Open `/admin/data-sources` (or `/admin/mapping/clients`).
3. Sign in as an Admin, and open the Data sources page for a tenant whose HubSpot import holds deal-company links, or whose MOCO import holds one user.

## Expected / Actual
Expected: step 2 shows that the page is for Admins only, without a sign-in link. Step 3 shows each record count with a correct English name, and the singular for one record (for example "1 person", "2 deal-company links").
Actual: step 2 shows the shared `NoAccessPage` text "Your account is in no AIAD group… sign in again" with a sign-in link. The user is in a group, so the text is false, and a new sign-in changes nothing. `/admin/mapping/clients` has a different, page-specific text. Step 3 shows "deal companys" and "1 people": the fallback in `frontend/src/features/data-sources/strings.ts` adds "s" to the raw entity key, and it never uses the singular.

Fix direction:
- `NoAccessPage` gets an Admin-only variant (title and description props, no sign-in link). Both Admin-only routes use it.
- The Data sources strings get a singular and a plural name for every entity key that the backend counts, and choose with `Intl.PluralRules`.

Severity: minor (wrong text; no data or access is wrong)

Linked story: AIAD-364 (REQ-087) and AIAD-365 (REQ-088), requirements: REQ-087, REQ-088, REQ-076

Brief: [docs/tasks/AIAD-410.md](../../tasks/AIAD-410.md) · Risk: risk:low · Estimate: S · Sprint: 2 (rank 319.5) · Branch: `fix/AIAD-410-data-sources-texts` · Approx. lines: 150 · Tokens: ≈0.6M

Source: PR #289 review (head b019301), findings 1 and 2.

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): backlog -> ready
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/297
- 2026-12-08 (orchestrator): in_review -> done
