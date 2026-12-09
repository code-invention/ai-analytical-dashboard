---
key: AIAD-459
type: task
title: Lint and test perf/ in CI and cover its dependencies in the SBOM and the audit
status: backlog
parent: AIAD-83
labels:
  - devops
  - risk:medium
estimate: S
---
## Goal
CI lints and tests `perf/` and the dependency checks cover it. This is follow-up work of AIAD-217 and is not sprint-3 work.

- Add to `.github/workflows/ci.yml`: `ruff check perf` and `pytest perf` with coverage of `perf/checks.py` (at least 80%). `.github/` is an always-check path: the main session pushes this branch.
- Decide how `perf/requirements.txt` (Locust, pytest) enters the SBOM and the audit. Option 1: a lockfile under `perf/`. Option 2: a recorded exclusion in `docs/sbom-report.md` at release. This is a Tech Lead decision. Record it in this item.

## Areas likely touched
- `.github/workflows/ci.yml`
- `perf/` (lockfile, if option 1)
- `docs/sbom-report.md` (if option 2)

## Acceptance checks
- Given a PR that breaks a rule in `perf/checks.py`, when CI runs, then the `pytest perf` step fails.
- Given a PR with a lint error in `perf/`, when CI runs, then the `ruff check perf` step fails.
- Given the `pytest perf` step, when it ends, then the coverage of `perf/checks.py` is at least 80% and the step reports it.
- Given the Tech Lead decision, when this item closes, then either a lockfile for `perf/` is in the SBOM and the audit, or `docs/sbom-report.md` lists `perf/` as a recorded exclusion.

## Dependencies
- AIAD-217

## Log
- 2026-12-09 (qa-engineer): created
