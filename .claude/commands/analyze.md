---
description: Check requirement traceability - every REQ needs a design element, a task and a test - and write the gap table
argument-hint: "[phase 1|2|3|4, default: the phase of the next pending gate]"
---
Check that every requirement can be traced from `docs/requirements.md` to design, tasks and tests.

1. Phase: use `$ARGUMENTS` if given, otherwise the phase of the next pending gate (Gate 1 → 1, Gate 2 → 2, Gate 3 → 3, Gate 4 → 4; PoC kickoff gate → 3).
2. Run `node scripts/trace.mjs --phase <phase> --out docs/traceability.md` (run `bash scripts/setup.sh` first if it fails on missing modules).
   It reads REQ IDs from `### REQ-xxx: <title>` headings and looks for them in `docs/architecture.md` and ADRs (design; gate packs `gate-*.md` are excluded), `docs/tasks/*.md` (tasks) and test files (tests).
3. Print the table. For each gap, name the agent that closes it: design → solution-architect, tasks → planner, tests → qa-engineer or the task's engineer. List references to unknown requirement IDs as possible scope creep.
4. Commit `docs/traceability.md` with the work it belongs to. Its table goes into the "Traceability" section of the next gate pack.

A gate pack with gaps for its phase must list each gap under "Decisions needed from the Tech Lead" (close it, defer it, or drop the requirement).
