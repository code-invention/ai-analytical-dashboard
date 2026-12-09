---
key: AIAD-448
type: task
title: "External: load the management question set and run it per onboarded
  tenant on Staging (Tech Lead and IT Operations)"
status: backlog
parent: AIAD-92
labels:
  - qa
  - risk:high
  - sprint-3
  - external
estimate: S
rank: 3231
---
## Goal
The Tech Lead and IT Operations load the COO-confirmed management question set into Staging with `aiad eval-cases import --tenant <key> <file>` (built by AIAD-213) and check that the Staging deploy runs it per onboarded tenant.

Why: the Tech Lead decided on 2026-12-09 that AIAD-213 builds and merges the code now, with tests on synthetic fixtures. The run on Staging cannot happen yet: no Staging stack exists, and the question set (AIAD-150) is open. This item holds that step.

Owner: Tech Lead and IT Operations (external; no agent work) · Requirements: REQ-080, REQ-041, REQ-078 · Sprint: 3 (rank 3231)

## Areas likely touched
- The Staging stack on the VM; the case file stays on the VM and never enters the repository, a ticket or a prompt (REQ-078).

## Acceptance checks
- Given the imported question set, when a Staging deploy ends, then each onboarded tenant has a management-set result, with a score >= 90% to pass (REQ-080).
- The result keeps no answer text (REQ-078).

## Dependencies
- AIAD-213
- AIAD-150

## Log
- 2026-12-09 (planner): created (Tech Lead decision 2026-12-09 on AIAD-213, relayed by the Orchestrator)
