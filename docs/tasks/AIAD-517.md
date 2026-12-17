# AIAD-517: Jira sign-in: report the stored account IDs to Atlassian and erase closed accounts

**Story:** AIAD-362 · **Requirement IDs:** REQ-077, REQ-097, REQ-067 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — personal data, a migration, and a new call to a provider.
**Depends on:** AIAD-507
**Branch:** `feat/AIAD-517-jira-account-report` off `development`

## Goal
Each stored Jira account ID of a tenant with a Jira sign-in goes to the Personal Data Reporting API of Atlassian once in 7 days. An account that Atlassian names as closed leaves AIAD.

## Context
- Atlassian asks for this before an app with personal data can be shared: "Sharing with anyone" in the developer console needs the confirmation "I've implemented the Personal Data Reporting API". Source: user privacy guide for developers, section "Report accounts for OAuth 2.0 authorization code grants (3LO) apps".
- `POST https://api.atlassian.com/app/report-accounts/`, at most 90 accounts in one call. Each account has `accountId` and `updatedAt` (the oldest time at which the app read the stored data). Answer 204: nothing to do. Answer 200: a list with the status `closed` or `updated`. Cycle: 7 days for each account.
- AIAD stores account IDs only (`raw.record`: `assignee_id` of an issue, `author_id` of a status change; `core.person_identity`). It stores no Jira name, email or avatar. The guide does not say if an ID alone is personal data. AIAD reports it, which is the careful reading.

## Decisions in this task
- **Tenants:** only a tenant with a Jira sign-in. An API token does not use the app.
- **Paused source:** the report goes on. The stored IDs stay during a pause, and the call reads nothing from Jira.
- **`updated`:** no action. A name or an email changed, and AIAD stores neither.
- **`closed`:** the ID leaves `raw.record` and `core.person_identity`, the issue has no assignee, and the status change has no author. The issue stays. A person that only Jira knows goes.
- **Read-only rule (REQ-067):** the report is one allowed POST path of the Jira client. It changes no data in Jira.

## Open points (with the registered app, AIAD-506)
- **Token.** The guide recommends the token of the account that owns the app. AIAD uses the sign-in of the tenant. The guide does not say if Atlassian accepts it. The first call with the registered app shows it.
- **`Cycle-Period` header.** The guide gives no unit. AIAD logs the header as a warning and keeps 7 days.
- **After "Remove access"** AIAD keeps the stored records and has no token to report them. The guide asks an app to erase personal data on uninstall. The Tech Lead decides if "Remove access" for Jira also erases the account IDs.
- A closed account can come back when Jira sends its ID again with a changed issue. The next report erases it again.

## Done when
- [ ] Given stored account IDs, when the job runs, then each ID goes to Atlassian one time in 7 days with the oldest read time, at most 90 in one call, and no ID of another tenant.
- [ ] Given the answer `closed`, then the ID is in no table of the tenant, the issue stays, and a person that MOCO also knows stays.
- [ ] Given a failed call, then the job fails without the answer text in a log, and the retry does not report an earlier batch again.
- [ ] Given a tenant with an API token or with no access, then no job reports.
- [ ] Coverage ≥ 80% on the changed lines; lint, types and CI green.
