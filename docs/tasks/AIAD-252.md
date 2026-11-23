# AIAD-252: Remove the brotli-libs CVE-2026-111497 exception by 2026-12-18

**Story:** AIAD-76 · **Requirement IDs:** none (runtime image) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes a Dockerfile and the Production runtime image (ADR-010 hand review; ADR-014).
**Depends on:** AIAD-251
**Branch:** `chore/AIAD-252-brotli-exception` off `development`
**ADRs:** ADR-016 (the exception and its expiry checks), ADR-014

## Goal
Pin a `nginx-unprivileged:1.31-alpine` digest whose brotli-libs is 1.2.1-r0 or newer. Until then the Tech Lead accepts CVE-2026-111497 (critical) in the frontend image. The exception ends on 2026-12-18.

## Constraints
- Keep the 1.31 mainline line (AIAD-251). Dependabot digest updates may deliver the fix; check them first.
- If no fixed image exists on 2026-12-11, escalate to the Tech Lead (ADR-016 check 3). The exception expires after 2026-12-18.

## Done when
- [ ] The pinned digest has brotli-libs >= 1.2.1-r0.
- [ ] A Trivy scan of the built image shows no CVE-2026-111497.
