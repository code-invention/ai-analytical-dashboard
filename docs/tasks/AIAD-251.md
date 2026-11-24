# AIAD-251: Upgrade the frontend runtime image from nginx 1.28 to nginx mainline 1.31

**Story:** AIAD-76 · **Requirement IDs:** none (runtime image) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes a Dockerfile and the Production runtime image (ADR-010 hand review; ADR-014).
**Depends on:** AIAD-236
**Branch:** `chore/AIAD-251-nginx-1-30` off `development`
**ADRs:** ADR-001 (stack: nginx), ADR-016 (nginx mainline 1.31 and the brotli-libs exception), ADR-014

## Goal
Replace `nginxinc/nginx-unprivileged:1.28-alpine` (1.28.2, last build of an unmaintained line) with `1.31-alpine` (1.31.7, mainline), pinned by digest. IT Operations requested it for CVE reasons. Tech Lead decision 2026-11-19: mainline, not stable 1.30, because 1.30.6 has 3 critical nginx CVEs that only the unpublished 1.30.7 fixes. The brotli-libs CVE-2026-111497 (critical, no fixed base image yet) is accepted until 2026-12-18; see AIAD-252.

## Constraints
- AIAD-236 stays in force: Dependabot keeps ignoring major and minor updates of `nginxinc/nginx-unprivileged`; patch and digest updates within 1.31 still arrive. Only the comment in `.github/dependabot.yml` changes.
- No change to `frontend/nginx.conf`, workflows, hooks or the sandbox.

## Done when
- [ ] `frontend/Dockerfile` uses `1.31-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e`.
- [ ] The built image serves `index.html` on 8080, `nginx -t` passes and the security headers are present.
- [ ] Frontend lint and tests pass; `backlog.mjs check` passes.
