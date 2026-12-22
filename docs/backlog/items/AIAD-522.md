---
key: AIAD-522
type: bug
title: "CI stops at the SBOM scan: a CRITICAL CVE in orjson 3.13.0 with no fixed
  version"
status: done
labels:
  - devops
  - risk:high
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/447
---
Environment: CI (workflow `ci`, job `sbom`), each pull request and `development`; first seen on PR #445 on 2026-12-18, still red on `development` at commit `5e29f4aa` (2026-12-21)

## Steps to reproduce
1. Open or update a pull request, or merge a pull request into `development`.
2. The workflow `ci` runs the job `sbom`.
3. The step "Scan for vulnerabilities" fails.

## Expected / Actual
Expected: the `sbom` job passes. After a merge into `development`, the workflow `deploy-dev` puts the new images on Dev.

Actual: Grype 0.122.1 reports CRITICAL CVE-2026-120506 (PYSEC-2026-4406, GHSA-x24x-6cph-g679) in `orjson 3.13.0`: a heap buffer overflow in `orjson.dumps()`. The step stops the job. The cause is not a change of a pull request: the Grype database rates the advisory as critical since 2026-12-18. No fixed version exists on 2026-12-21. The versions 3.10.6 to 3.13.0 are affected, and 3.13.0 is the newest release. `langgraph-checkpoint-postgres`, `langgraph-sdk` and `langsmith` bring orjson in, so AIAD cannot remove it. The `audit` job accepts the same advisory until 2027-01-15 (AIAD-480).

Effect: no pull request has a green CI, so no pull request merges on the checklist. `deploy-dev` starts only after a green `ci` run on `development`, so no merge reaches Dev. The last deploy is commit `d27f1e21` (2026-12-17). The image scan of `deploy-dev` uses the same Grype data and the `api` image holds `orjson 3.13.0`, so the scan gate is expected to stop on the same finding.

Possible fixes (the Tech Lead decides): a dated exception in the `sbom` job and in the image scan allow-list, which accepts the risk for a limited time; or wait for a fixed orjson version.

Severity: major

## Log
- 2026-12-21 (main-session): created
- 2026-12-21 (main-session): backlog -> in_progress
- 2026-12-21 (main-session): Tech Lead decision 2026-12-21: accept CVE-2026-120506 for orjson 3.13.0 in the SBOM scan and in the api image until 2027-01-15 (ADR-018). AIAD-523 removes the exception.
- 2026-12-21 (main-session): in_progress -> in_review
- 2026-12-21 (main-session): Close (#447): Bot APPROVE on efbdf6e6. The sbom job of the PR is green: Grype ignored 1 match and still lists the three other orjson findings (2 high, 1 medium). The Tech Lead merges in person (ADR-018 is in project/decisions/). After the merge: confirm the green ci run on development and the scan and deploy jobs of deploy-dev; if the image scan reports another ID for the finding, change the id of the allow-list entry.
- 2026-12-21 (main-session): in_review -> done
