# syntax=docker/dockerfile:1
FROM python:3.15-slim-bookworm@sha256:96599df822d0e1c6bb700014a05c7f3c8cabc6e0f7ff3c4f9f69cee033b4b5d9 AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.15-slim-bookworm@sha256:96599df822d0e1c6bb700014a05c7f3c8cabc6e0f7ff3c4f9f69cee033b4b5d9 AS runtime
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN groupadd --system --gid 10001 aiad \
    && useradd --system --uid 10001 --gid aiad --no-create-home --shell /usr/sbin/nologin aiad \
    && mkdir -p /var/lib/aiad/uploads \
    && chown aiad:aiad /var/lib/aiad/uploads
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
USER aiad
EXPOSE 8000
CMD ["uvicorn", "aiad.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
