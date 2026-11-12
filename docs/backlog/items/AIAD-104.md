---
key: AIAD-104
type: task
title: Scaffold the Python backend package and GET /health
status: done
parent: AIAD-74
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1010
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/13
---
## Goal
The repository has a runnable FastAPI app in the package `aiad` with `GET /health` (200 when `SELECT 1` succeeds within 2 s, else 503, body `{"status":"ok"}` only), plus lint, type check and tests.

Brief: [docs/tasks/AIAD-104.md](../../tasks/AIAD-104.md) · Requirements: REQ-062 · Sprint: 1 · Branch: `chore/AIAD-104-backend-scaffold-health`

## Areas likely touched
- `backend/pyproject.toml` (uv; Python 3.12; FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, structlog; dev: pytest, pytest-asyncio, ruff, mypy, coverage)
- `backend/src/aiad/main.py` (app factory), `backend/src/aiad/health.py`, `backend/src/aiad/config.py` (pydantic-settings, env names from architecture §12)
- Module folders from architecture §2 ("Module layout"), empty `__init__.py` only where needed
- `backend/Dockerfile` (multi-stage, non-root user, no dev deps)

## Acceptance checks
- Given the API and the database run, when `GET /health` is called, then it returns 200 and `{"status":"ok"}`.
- Given the database is down or slower than 2 s, when `GET /health` is called, then it returns 503 with the same minimal body.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (planner): backlog -> ready
- 2026-11-11: ready -> in_progress
- 2026-11-11: in_progress -> in_review
- 2026-11-12 (orchestrator): in_review -> done
