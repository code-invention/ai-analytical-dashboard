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

> Note: the Tech Lead decision of 2026-12-01 (option a) replaces the first item. The digest stays at brotli-libs 1.2.0-r1, and the upgrade layer supplies 1.2.1-r0.

## Tech Lead decision, 2026-12-01: fallback option (a)
If upstream still has no fixed image on 2026-12-11, use option (a). Do not start it before 2026-12-11. If a fixed upstream digest or a Dependabot PR appears first, use that instead.
- In `frontend/Dockerfile`, switch to `USER root`, run `apk upgrade --no-cache brotli-libs` with a lower bound of 1.2.1-r0, then switch back to the unprivileged user. Keep the upstream digest pin.
- Add an ADR-016 amendment. It says why the layer exists and that the layer is removed as soon as the upstream image includes the fix.
- A Trivy scan of the built image must show no CVE-2026-111497.
- The task stays risk:high. The Tech Lead merges it.
- Check on 2026-12-01: the upstream digest is still `sha256:b5047b9b…` (pushed 2026-10-19, brotli-libs 1.2.0-r1). No Dependabot PR exists.

## Tech Lead decision, 2026-12-01 (later): start option (a) now
The Tech Lead moved the start of option (a) forward to 2026-12-01, so that sprint 1 can close. Do not wait for 2026-12-11 or for the upstream image. The CVE-2026-111497 exception ends with this change: remove its allowlist entry, so that CI fails if the CVE comes back.
