---
key: AIAD-517
type: task
title: "Jira sign-in: report the stored account IDs to Atlassian and erase
  closed accounts"
status: in_review
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/439
---
## Goal
AIAD meets the Atlassian rule for an OAuth 2.0 (3LO) app that stores personal data: it reports each stored Jira account ID once in 7 days, and it erases an account that Atlassian names as closed. Then the Tech Lead can confirm the Personal Data Reporting API in the Atlassian console and share the app with clients.

Brief: [docs/tasks/AIAD-517.md](../../tasks/AIAD-517.md) · Requirements: REQ-077, REQ-097, REQ-067 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-517-jira-account-report`

## Areas likely touched
- `backend/src/aiad/sync/jira_accounts.py`, `backend/src/aiad/worker.py`, a migration, `docs/architecture.md`, `docs/technical/data-model.md`.

## Acceptance checks
- See the brief, "Done when".

## Dependencies
- AIAD-507

## Log
- 2026-12-17 (orchestrator): created. The Tech Lead asked for it ("do whatever is needed for jira").
- 2026-12-17 (orchestrator): in_progress -> in_review
