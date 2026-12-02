---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-001: Application stack (React + TypeScript frontend, Python + FastAPI backend)

## Context
PRD section 7 fixes the stack. This ADR records it. One developer builds AIAD in three sprints. The backend must host an AI agent (LangGraph), connectors, a job worker and a REST + SSE API. The frontend is a desktop dashboard app with charts, tables, a drag-and-resize grid and a chat panel. `CLAUDE.md` allows Node.js + TypeScript, .NET or Python, and React or Angular. Requirements served: REQ-024 to REQ-028, REQ-035, REQ-071, REQ-076, REQ-083 (frontend); REQ-001, REQ-037, REQ-040, REQ-050 (backend).

## Decision
- **Frontend:** React + TypeScript, built with Vite into static files that `web` (nginx) serves. No Node server at runtime. TanStack Router (or React Router), TanStack Query, TanStack Table, shadcn/ui (Radix + Tailwind), ECharts, react-grid-layout. Node 22 LTS for the build only.
- **Backend:** Python 3.12, FastAPI (async), Pydantic v2, SQLAlchemy 2 (async, asyncpg) and Alembic. One image runs the `api` and the `worker` services with different commands.
- **Quality tools:** Ruff and mypy (strict) for Python; ESLint, Prettier and `tsc --strict` for TypeScript; pytest, Vitest, Playwright with axe-core.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **React + TS / Python + FastAPI (chosen)** | LangGraph, OpenAI SDK, pgvector and data libraries are Python-first; FastAPI gives OpenAPI and SSE; React has the best chart and grid ecosystem (ECharts, react-grid-layout, TanStack) | Two languages; types are shared only through the OpenAPI schema (generate the TS client) |
| Node.js + TypeScript full stack (NestJS/Fastify + LangGraph.js) | One language; shared types | LangGraph.js and the Postgres checkpointer are less mature; data-processing libraries (XLSX, pandas-type work) are weaker |
| .NET 8 (ASP.NET Core + Semantic Kernel) + Angular | Strong typing, mature on Microsoft hosting | No LangGraph (PRD fixes LangGraph); Semantic Kernel has a different agent model; slower for one Python-skilled developer |

## Consequences
- The OpenAPI file `docs/api/openapi.yaml` is the contract; the frontend generates its typed client from it, and CI runs contract tests.
- shadcn/ui gives accessible Radix primitives (REQ-076). react-grid-layout has no keyboard support, so the team adds keyboard move and resize controls (REQ-026).
- The libraries have permissive licences (MIT, Apache-2.0, BSD), except psycopg 3, which is LGPL-3.0. LGPL-3.0 is allowed: AIAD links it dynamically, and the blocked list is GPL-3.0, AGPL-3.0 and SSPL. GPG is a host tool and is not shipped. The SBOM and licence check in CI confirm this.

## Amendments
- 2026-11-23, ADR-016: the frontend runtime image uses nginx mainline 1.31 (`nginxinc/nginx-unprivileged:1.31-alpine`, pinned by digest), with a time-limited brotli-libs CVE exception until 2026-12-18.
- 2026-12-01, ADR-016 amendment (AIAD-252): the brotli-libs exception ended; the Dockerfile upgrades brotli-libs to 1.2.1-r0.
- 2026-12-02, AIAD-292 (Tech Lead decision): the api builder and runtime images move from `python:3.12-slim-bookworm` to `python:3.12-slim-trixie` (digest pinned) because bookworm has no fix for CVE-2026-5450 and CVE-2025-7458. The Tech Lead decided this on 2026-12-02.
