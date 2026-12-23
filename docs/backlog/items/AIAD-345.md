---
key: AIAD-345
type: task
title: "Runbook: run seed-dashboards with docker compose run migrate and
  IMAGE_TAG set"
status: ready
parent: AIAD-41
labels:
  - devops
  - docs
  - risk:low
estimate: S
rank: 4020
---
## Goal
Document in `docs/runbook.md` how to run `aiad seed-dashboards <tenant>` on a VM: with the one-off `migrate` service (`IMAGE_TAG=<deployed SHA> docker compose run --rm migrate aiad seed-dashboards <tenant>`, as `deploy/deploy.sh` runs `migrate`) and `IMAGE_TAG` set to the deployed commit SHA. The VM `.env` holds only the placeholder `IMAGE_TAG`; `deploy/deploy.sh` exports the real SHA only during a deploy. Without it the command fails or uses the wrong image. Risk: risk:low (docs only). Estimate: S.

Brief: [docs/tasks/AIAD-345.md](../../tasks/AIAD-345.md).

Requirements: REQ-029 · Sprint: not planned (rank 4020, after sprint 3; the Tech Lead assigns the sprint)

## Areas likely touched
- `docs/runbook.md` (section "Management Overview dashboard (AIAD-184)", and the re-seed line of PR #252 / AIAD-185 if that PR merges first)

## Acceptance checks
- The runbook gives one copy-paste command with `IMAGE_TAG` set, says where to read the deployed SHA, and says why the `.env` value does not work.
- End-to-end check: `IMAGE_TAG=0000000000000000000000000000000000000000 docker compose -f deploy/compose.yaml --env-file deploy/.env.example --profile migrate config --services | grep -x migrate` succeeds (the service the runbook names).

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the Dev facts of 2026-12-07 (relayed by the Orchestrator). No sprint label; rank 4020. PR #252 (AIAD-185) may add a re-seed line to docs/runbook.md (on 2026-12-07 its file list does not include docs/runbook.md); reuse it if it merges first.
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
