---
key: AIAD-278
type: task
title: "CI: scan the web and api runtime images with Trivy or Grype, fail on
  CRITICAL, allowlist with expiry dates"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/162
---
## Goal
CI does not scan the runtime images. After AIAD-252 the Dockerfile version check guards only CVE-2026-111497 (ADR-016 amendment, 2026-12-01); no CI job finds any other new critical CVE in the `web` or `api` image. Add an image scan (Trivy or Grype) of both images in the build of deploy-dev and promote-staging that fails on CRITICAL, with an allowlist whose entries carry an expiry date, like `scripts/audit-gate.mjs`. From the AIAD-252 review, finding 3. The change touches `.github/workflows/`, so it ends with a local commit (ADR-014).

Brief: [docs/tasks/AIAD-278.md](../../tasks/AIAD-278.md) · Sprint: 2 · Branch: `ci/AIAD-278-image-scan`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml`
- an allowlist file and a gate script under `scripts/`

## Acceptance checks
- Given an image with a CRITICAL finding that is not allowlisted, when the workflow runs, then the job fails before the deploy.
- Given an allowlist entry past its expiry date, when the workflow runs, then the job fails.

## Dependencies
- AIAD-252

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-02 (planner): brief written (docs/tasks/AIAD-278.md)
- 2026-12-02 (backend-engineer): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
