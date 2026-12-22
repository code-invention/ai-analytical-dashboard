---
key: AIAD-523
type: task
title: Remove the orjson exception from the SBOM scan and the image scan
  allow-list before 2027-01-30
status: backlog
labels:
  - devops
  - risk:high
estimate: S
---
## Goal
No exception stays longer than its reason, and no expired exception stops CI or a deploy. Three places accept `orjson 3.13.0` up to and including 2027-01-29 (ADR-018, Amendment 2026-12-22; first 2027-01-15): the `sbom` job and the image scan allow-list (CVE-2026-120506, ADR-018), and the pip-audit step of the `audit` job (four advisories, AIAD-480). From 2027-01-30 the `sbom` job, the `audit` job and each deploy fail, also when orjson has a fixed version.

## Areas likely touched
- `.github/workflows/ci.yml` (jobs `sbom` and `audit`), `deploy/image-scan-allowlist.json`, `deploy/tests/test_sbom_exception.py`, `backend/uv.lock`, `docs/runbook.md` ("Image scan", "SBOM scan in CI"), `docs/security/review-pack.md` (row A06).

## Acceptance checks
- orjson has a fixed version: `backend/uv.lock` holds it. The `sbom` job has no exception step, the pip-audit step has no `--ignore-vuln` flag and no expiry check, the allow-list has no orjson entry, and `deploy/tests/test_sbom_exception.py` is gone.
- orjson has no fixed version by 2027-01-27: the Tech Lead decides on a new date in ADR-018, and the three places have it.
- The `sbom` and `audit` jobs pass. The `scan` and `deploy` jobs of `deploy-dev` pass after the merge.
- If the entry is on `main`, the removal or the new date reaches `main` with a release PR before 2027-01-30, and the `scan` job of `promote-staging` passes.

## Dependencies
- AIAD-522

## Log
- 2026-12-21 (main-session): created
- 2026-12-22 (main-session): Tech Lead decision 2026-12-22: no orjson fix yet; the three places end on 2027-01-29 (AIAD-525).
