---
key: AIAD-513
type: task
title: "Data sources page: show the warning of the provider after a removal or a
  replacement of a sign-in access"
status: done
parent: AIAD-361
labels:
  - frontend
  - risk:medium
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/434
---
## Goal
When a provider does not confirm the end of a sign-in access, the Admin sees a warning that says where to remove the AIAD connection in the settings of the provider. Brief: `docs/tasks/AIAD-513.md`.

## Areas likely touched
`frontend/src/features/data-sources/` (`ManagePanel.tsx`, `ConnectDialog.tsx`, `DataSources.tsx`, `manage.ts`, `connect.ts`), `frontend/src/routes/admin/data-sources.tsx`.

## Acceptance checks
- After "Remove access" with a `warning` in the answer, the page shows the warning until the Admin closes it (REQ-095).
- After a connect call with a `warning` in the answer, step 2 shows the warning (REQ-095).
- After the return of a sign-in with `revoke=failed`, step 2 shows the warning with the provider name, and the flag leaves the URL (REQ-095, REQ-097).
- A crafted flag without a stored sign-in access shows no warning (REQ-097).
- Each warning has the role `alert`; 0 serious or critical axe violations (REQ-076).

## Dependencies
AIAD-469, AIAD-494

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Built in PR 434 with AIAD-494, 499 and 500 (batch approval of the Tech Lead, 2026-12-17). The page also accepts the flag revoke=none (PR 433): one text for both flag values. It names the case of another account, because AIAD cannot tell if the new sign-in used the same account.
- 2026-12-17 (orchestrator): in_review -> done
