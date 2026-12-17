# AIAD-513: Data sources page: show the warning of the provider after a removal or a replacement of a sign-in access

**Story:** AIAD-361 · **Requirement IDs:** REQ-095, REQ-096, REQ-097, REQ-076 · **Labels:** frontend · **Estimate:** S
**Risk:** risk:medium — The page shows a text of the server about a sign-in access. It reads no secret and changes no data.
**Depends on:** AIAD-469, AIAD-494
**Branch:** `feat/AIAD-494-connect-with-provider` off `development` (batch with AIAD-494, 499, 500) · **Approx. changed lines:** 120
**Planned:** 2026-12-17 (main session), from finding 1 of the second review of PR 431.

## Goal
When a provider does not confirm the end of a sign-in access, the Admin sees a warning that says where to remove the AIAD connection in the settings of the provider. This closes the last "Done when" item of AIAD-469 (ADR-009 item 8).

## Context
- `DELETE /api/admin/connectors/{source}/credentials` answers 204, or 200 with `{"warning": "<text>"}` when the revoke failed or the provider has no revoke call.
- `POST /api/admin/connectors/{source}/connect` adds `warning` to its answer when the saved key replaced a sign-in access whose end the provider did not confirm.
- The sign-in callback adds the fixed flag `revoke=failed` to its success redirect (`/admin/data-sources?connect=<source>&step=2&revoke=failed`) in the same case.
- Page code: `frontend/src/features/data-sources/` (`ManagePanel.tsx`, `ConnectDialog.tsx`, `DataSources.tsx`, `manage.ts`, `connect.ts`) and the route `frontend/src/routes/admin/data-sources.tsx`.
- The texts of the two answers come from the server. The page builds the text for the flag from the provider name only; the flag carries no value of the provider.

## Constraints
- The page shows the server text as text only (no HTML). No token and no source ID is in a text.
- The flag leaves the URL after the page read it, as the other return values do.
- A crafted link with `revoke=failed` shows the warning only when the server says that a sign-in access is stored.
- Synthetic data only in tests (ADR-008). One PR into `development` with AIAD-494, 499 and 500.

## Out of scope
- A change of the API.

## Done when
- [ ] Given "Remove access" and an answer with `warning`, then the panel closes and the page shows the warning until the Admin closes it; with a 204 answer the page shows no warning (REQ-095).
- [ ] Given a passed connect call whose answer has `warning`, then step 2 shows the warning under the result (REQ-095).
- [ ] Given the return of a sign-in with `step=2&revoke=failed` and a stored sign-in access, then step 2 shows the warning with the provider name, and the flag leaves the URL (REQ-095, REQ-097).
- [ ] Given a crafted link with `revoke=failed` and no stored sign-in access, or another value of the flag, then no warning shows (REQ-097).
- [ ] Each warning has the role `alert`, and the page with a warning has 0 serious or critical axe violations (REQ-076).
- [ ] Tests carry their requirement IDs in the Vitest and Playwright titles. Screenshots of the two new states at 1280 px and at 200% zoom.
- [ ] Item AIAD-513 and item AIAD-469 move to `done` when this task is merged.
