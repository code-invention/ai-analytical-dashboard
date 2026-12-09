---
key: AIAD-206
type: task
title: Build the Admin audit log, AI usage and AI caps screens
status: done
parent: AIAD-68
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 3160
pr: "372"
---
## Goal
Admins filter the audit log by user, date and tool, open an entry (content per role), see tokens and cost per day and month with the share of the cap and the 80% warning, and save token and cost caps.

Brief: [docs/tasks/AIAD-206.md](../../tasks/AIAD-206.md) · Requirements: REQ-056, REQ-059, REQ-060 · Sprint: 3 · Branch: `feat/AIAD-206-admin-audit-usage-caps-screens`

## Areas likely touched
- `frontend/src/routes/admin/audit.tsx`, `admin/ai-usage.tsx`, `frontend/src/features/admin/ai/*`
- tests next to the components

## Acceptance checks
- Given filters, when applied, then the list updates (REQ-056).
- Given usage at 85%, when shown, then a text warning appears (REQ-059, REQ-060).
- Given new caps, when saved, then the screen shows them (REQ-060).

## Dependencies
- AIAD-204
- AIAD-205
- AIAD-169

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09: PR #372
- 2026-12-09 (orchestrator): The reviewer raised the risk from risk:medium to risk:high in the review of PR #372: the PR adds the first UI for audit entries, which are in the PII inventory.
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): one PR of about 1,050 changed lines, above the 400-line target. The split rule of the brief is not applied, because the three screens are tightly linked. PR #372, Bot review APPROVE on ee28c0f2.
