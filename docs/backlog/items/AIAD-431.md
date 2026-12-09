---
key: AIAD-431
type: task
title: "External: Tech Lead lets the SubagentStop verify hook run the backend
  database tests (AIAD_TEST_DATABASE_URL)"
status: backlog
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-3
  - external
estimate: S
rank: 2928
---
## Goal
The SubagentStop verify hook lets a backend agent finish when its change is good, also on a machine where `AIAD_TEST_DATABASE_URL` is not set. Today the hook fails, so backend agents stall and the main session must finish their hand-off.

This item is for the Tech Lead. `.claude/` and `project/project.yaml` are Tech Lead merge paths, and no agent may change the hook, the permissions or the sandbox without the Tech Lead (CLAUDE.md, Safety). An agent does not pick it up as a build task.

Facts:
- `.claude/hooks/verify.sh` runs `commands.lint` and `commands.test` from `project/project.yaml` for `backend-engineer`, `frontend-engineer` and `devops-engineer`. Exit 2 keeps the agent working.
- `commands.test` (`project/project.yaml`, line 71) runs `uv run coverage run -m pytest && uv run coverage report` for the backend. `backend/pyproject.toml` sets `fail_under = 80`.
- Without `AIAD_TEST_DATABASE_URL`, the `integration` tests (PostgreSQL 16) skip. Total coverage then falls to about 70%, `coverage report` fails and the hook blocks the agent. The full suite also runs for each agent, so parallel backend agents slow each other down.

Options for the Tech Lead:
- (a) The hook starts a throw-away PostgreSQL container (as CI does) and sets `AIAD_TEST_DATABASE_URL` for the test step.
- (b) The hook skips the coverage gate when `AIAD_TEST_DATABASE_URL` is not set, and runs the tests only. CI keeps the coverage gate on changed lines.
- (c) The dev container (`.devcontainer/`) starts PostgreSQL and sets the variable for every session.

Requirements: none (agent tooling) · Risk: risk:medium (it changes the verification gate of every engineer agent) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it) · Owner: Tech Lead (external)

Source: main-session observation during sprint 2 (finding 12); backend agents stalled in the hook in sprint 2.

## Areas likely touched
- `.claude/hooks/verify.sh`, `project/project.yaml` or `.devcontainer/` (all Tech Lead merge paths).

## Acceptance checks
- Given a backend agent whose tests pass, when the hook runs on a machine without `AIAD_TEST_DATABASE_URL`, then the agent can finish (option b), or the database tests run and the coverage gate holds (options a and c).
- The Tech Lead's choice is recorded on this item.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
