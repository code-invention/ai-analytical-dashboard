# Build stage needs Node 22 only; the runtime image serves static files with nginx.
FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.31-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e AS runtime
# ADR-016 (AIAD-252, AIAD-291): upstream still ships vulnerable packages. Upgrade them and
# fail the build when a package stays below the fixed version.
# brotli-libs CVE-2026-111497, curl and libcurl CVE-2026-86411/86413/86414/87861/87866/92388/94265,
# zlib CVE-2026-4738. Remove a package from the list once the upstream digest ships the fixed version.
USER root
RUN set -eu; \
    apk upgrade --no-cache brotli-libs curl libcurl zlib; \
    for want in brotli-libs:1.2.1-r0 curl:8.23.0-r0 libcurl:8.23.0-r0 zlib:1.4-r0; do \
      pkg="${want%%:*}"; min="${want#*:}"; \
      v="$(apk list --installed "$pkg" | sed -E "s/^${pkg}-([^ ]+) .*/\1/")"; \
      echo "$pkg $v"; \
      case "$(apk version -t "$v" "$min")" in '>'|'=') ;; *) echo "$pkg $v < $min" >&2; exit 1 ;; esac; \
    done
USER 101
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
