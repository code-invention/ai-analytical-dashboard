# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN groupadd --system --gid 10001 aiad \
    && useradd --system --uid 10001 --gid aiad --no-create-home --shell /usr/sbin/nologin aiad
WORKDIR /app
COPY --from=builder --chown=aiad:aiad /app/.venv /app/.venv
USER aiad
EXPOSE 8000
CMD ["uvicorn", "aiad.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
