# Build stage needs Node 22 only; the runtime image serves static files with nginx.
FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.31-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e AS runtime
# ADR-016 (AIAD-252): upstream still ships brotli-libs 1.2.0-r1 (CVE-2026-111497).
# Remove this layer once the upstream digest ships brotli-libs >= 1.2.1-r0.
USER root
RUN apk upgrade --no-cache brotli-libs \
    && v="$(apk list --installed brotli-libs | sed -E 's/^brotli-libs-([^ ]+) .*/\1/')" \
    && echo "brotli-libs $v" \
    && case "$(apk version -t "$v" 1.2.1-r0)" in '>'|'=') ;; *) echo "brotli-libs $v < 1.2.1-r0" >&2; exit 1 ;; esac
USER 101
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
