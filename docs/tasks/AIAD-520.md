# AIAD-520: "Remove access" ends the Asana sign-in at Asana

**Story:** AIAD-489 · **Requirement IDs:** REQ-095, REQ-099 · **Labels:** backend · **Estimate:** S
**Risk:** risk:high — a sign-in access of a provider (auth).
**Depends on:** none
**Branch:** `fix/AIAD-520-asana-revoke-token` off `development`

## Goal
"Remove access" sends the token that the revoke call of the provider takes. Source: check of the Asana sign-in on Dev, 2026-12-17, and https://developers.asana.com/docs/oauth ("Access tokens (i.e., bearer tokens) will be rejected").

## Constraints
- No token in a log, a response or an exception text (REQ-070).
- The change of the rule is a note in ADR-009, so the Tech Lead merges the PR in person.

## Out of scope
- The approval page of Asana. The Asana documentation has no parameter that forces it.

## Done when
- [ ] Given a stored Asana sign-in, when an Admin selects "Remove access", then the revoke call gets the refresh token.
- [ ] Given a stored Notion sign-in, then the revoke call gets the access token, and a 401 refreshes once, as before.
- [ ] Given a refused Asana refresh token, then AIAD sends no second call, and the page says where to remove the connection.
- [ ] Coverage ≥ 80% on the changed lines; lint, types and CI green.
- [ ] After the merge, on Dev: "Remove access" for Asana shows no warning, and AIAD is no longer under "Authorized integrations" in the Asana settings. The result goes into the AIAD-503 log.
