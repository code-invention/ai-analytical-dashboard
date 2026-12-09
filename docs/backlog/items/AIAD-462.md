---
key: AIAD-462
type: task
title: "AI admin screens: cap-reached alert on the caps screen, empty audit
  content, focus on Day/Month and in the detail panel, access tests, one time
  zone"
status: backlog
parent: AIAD-68
labels:
  - frontend
  - risk:high
estimate: M
---
## Goal
Non-blocking findings of the PR #372 review (AIAD-206, APPROVE on ee28c0f2):
1. Finding 1 (REQ-060): the caps screen shows no alert when a cap is reached (`frontend/src/features/admin/ai/AiCaps.tsx` line 110). It alerts only on `data.warning`, and the backend sets that flag only for `0.8 <= share < 1` (`backend/src/aiad/agent/guard.py` lines 66-67). Work out "reached" from month-to-date >= cap (tokens or cost), show the same error alert as the usage screen, and add a `[REQ-060]` test for 100%.
2. Finding 2 (REQ-056): empty audit content renders as an empty grey box (`AuditLog.tsx` line 56). `input_summary` is `NOT NULL DEFAULT ''` (migration 0025), so `content` can be `""`. Use `entry.content ? … : …` and add a test with `content: ''`.
3. Finding 3 (REQ-076, WCAG 2.4.3): a switch of Day/Month loses the keyboard focus, because the skeleton replaces the control (`frontend/src/features/admin/ai/api.ts` line 68, `AiUsage.tsx` lines 73-84). Add `placeholderData: keepPreviousData`, as in `features/client360/api.ts`.
4. Finding 4 (REQ-059, REQ-060): no test checks that `/admin/ai-usage` and `/admin/ai-caps` refuse a Management-only user (`frontend/src/routes/admin/ai-usage.tsx` lines 18 and 23). Add tests with `roles: ['management']` that expect "Only Admins can open this page." and no `/api/admin/ai-*` call.
5. Finding 5 (nit): the audit filter uses the browser time zone for day boundaries, and the table shows `Europe/Berlin` (`api.ts` lines 31-32, `format.ts` line 4). Use one zone for both.
6. Finding 6 (nit): the token cap field uses `inputMode="decimal"` (`AiCaps.tsx` line 61). Tokens are whole numbers: use `numeric`.
7. Finding 7 (nit, REQ-076): the focus does not move into or out of the audit detail panel (`AuditLog.tsx` lines 147 and 169). Move it to the panel heading on Open, and back to the Open button of the row on Close.

Not in scope: finding 8 (the risk text in the PR body of a merged PR). The scope question of the review (the audit API also accepts Management, the UI is Admin-only) is a `Tech Lead check:` line, not a finding.

Source: PR #372 review, findings 1 to 7. Requirements: REQ-056, REQ-059, REQ-060, REQ-076 · Not planned in a sprint (no brief; the Tech Lead plans it). Risk: risk:high (the audit screen shows stored question, SQL and result text; PII inventory).

## Areas likely touched
- `frontend/src/features/admin/ai/AiCaps.tsx`, `AiUsage.tsx`, `AuditLog.tsx`, `api.ts`, `format.ts` and their tests
- `frontend/src/routes/admin/ai-usage.tsx`, `ai-caps` route tests

## Acceptance checks
- Given a month-to-date use at or above a cap, then the caps screen shows the cap-reached alert (REQ-060).
- Given an audit entry with empty content, then no empty box is shown (REQ-056).
- Given a keyboard user on the usage screen, when the user switches Day/Month, then the focus stays on the control (REQ-076).
- Given a Management-only user, when the user opens `/admin/ai-usage` or `/admin/ai-caps`, then the page refuses access and makes no AI admin API call (REQ-059, REQ-060).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #372 review (findings 1 to 7)
