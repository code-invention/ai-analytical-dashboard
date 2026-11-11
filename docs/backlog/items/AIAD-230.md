---
key: AIAD-230
type: task
title: "Fix the open PR #6 review findings: risk labels, AIAD-197 checks, plan
  counts, spend note"
status: done
parent: AIAD-91
labels:
  - docs
  - risk:high
  - sprint-1
estimate: S
rank: 1445
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/7
---
## Goal
Fix the findings of the last PR #6 code review (2026-11-11 08:35 UTC) that Gate 3 accepted as open: risk:high for AIAD-144, 147, 193, 194 and 197, the missing AIAD-197 checks, the new counts in `docs/plan.md`, and the lower-bound note on the Phase 3 spend. Findings 3 and 4 are skipped (the Gate 3 pack is approved).

Brief: [docs/tasks/AIAD-230.md](../../tasks/AIAD-230.md) · Requirements: REQ-047, REQ-077, REQ-079 · Sprint: 1 · Branch: `docs/AIAD-230-pr6-review-followups`

## Areas likely touched
- `docs/tasks/`, `docs/backlog/items/`, `docs/plan.md`, `docs/metrics.md`

## Acceptance checks
- Given the five tasks, when the board is listed, then each has `risk:high`.
- Given AIAD-197, when its brief is read, then Done when checks masking, confirm/save and file deletion (REQ-047, REQ-077).
- Given `docs/plan.md`, when the counts are compared with `backlog.mjs list`, then they match.

## Dependencies
- none

## Log
- 2026-11-11 (orchestrator): created
- 2026-11-11 (orchestrator): backlog -> in_progress
- 2026-11-11 (orchestrator): Finding 8 (REQ-078 over-count) stays open: scripts/trace.mjs collects every REQ ID in the whole brief (index over docs/tasks, regex REQ-\d{3,}). Counting only the 'Requirement IDs' line needs a script change, which is out of scope here. Options: (a) a trace.mjs change in its own devops task, or (b) drop 'REQ-078' from the constraint boilerplate in the briefs. Findings 3 and 4 skipped: Gate 3 is approved. Finding 5: ADR-014 on branch docs/AIAD-99-adr-014-approval-v2.
- 2026-11-11 (orchestrator): risk:medium -> risk:high (the PR also closes AIAD-103); rank 1450 -> 1445 (unique); REQ-078 dropped from the constraints; AIAD-144 store=false check added (PR #7 review round 1)
- 2026-11-11 (orchestrator): in_progress -> in_review
- 2026-11-11: in_review -> done
