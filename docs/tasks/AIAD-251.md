# AIAD-251: Upgrade the frontend runtime image from nginx 1.28 to nginx stable 1.30

**Story:** AIAD-76 · **Requirement IDs:** none (runtime image) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes a Dockerfile and the Production runtime image (ADR-010 hand review; ADR-014).
**Depends on:** AIAD-236
**Branch:** `chore/AIAD-251-nginx-1-30` off `development`
**ADRs:** ADR-001 (stack: nginx stable), ADR-014

## Goal
Replace `nginxinc/nginx-unprivileged:1.28-alpine` (1.28.2, last build of an unmaintained line) with `1.30-alpine` (1.30.6, stable), pinned by digest. IT Operations requested it for CVE reasons. Mainline 1.31 is not used: the stack decision is nginx stable.

## Constraints
- AIAD-236 stays in force: Dependabot keeps ignoring major and minor updates of `nginxinc/nginx-unprivileged`. Only the comment in `.github/dependabot.yml` changes.
- No change to `frontend/nginx.conf`, workflows, hooks or the sandbox.

## Done when
- [ ] `frontend/Dockerfile` uses `1.30-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03`.
- [ ] The built image serves `index.html` on 8080, `nginx -t` passes and the security headers are present.
- [ ] Frontend lint and tests pass; `backlog.mjs check` passes.
