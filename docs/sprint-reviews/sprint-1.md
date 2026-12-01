# Sprint 1 review
<!-- Written by /sprint-review to docs/sprint-reviews/sprint-1.md. Goal: the Tech Lead can still explain the codebase without reading every PR. -->

**Period:** 2026-11-11 → 2026-12-01 · **Merged PRs:** 110 · **Items done:** 78 sprint-1 items (all agent tasks; 4 external items open) · **Token spend this sprint:** ≈50.9M tokens of the 80M Sprint 1 cap, about 64% (Orchestrator running total; basis: uncached input + cache writes + output; not re-measured from the session logs for this review)

The period starts on the Gate 3 approval date (2026-11-11). It includes the Sprint 0 work on that day (PRs #6 to #12: Gate 3 pack, ADR-014 and the rule edits).

Open sprint-1 items, all external: AIAD-112 (IT Ops: Dev and Staging `.env`, in progress), AIAD-149 (IT Ops: memory review after the first backfill), AIAD-150 (Management: question set and metric approval), AIAD-259 (Staging login group map after the first release). AIAD-141 moved to Sprint 2 (Tech Lead, 2026-12-01).

## Sprint 1 in short

- **Platform:** the backend (FastAPI, package `aiad`) and the frontend (React shell) exist. CI runs lint, types, tests, coverage, secret scan, audits, a Compose check and a Compose e2e job. Dev deploys on every merge over the SSH forced command. Staging deploys from `main`.
- **Database:** 20 Alembic migrations (0001 to 0020). They add the roles, the schemas `raw`/`core`/`curated`/`app`, row-level security per tenant, and a tenant isolation test suite.
- **Auth:** Entra ID login through the BFF, an httpOnly session cookie, CSRF double-submit, roles from Entra groups, a tenant switch and route role guards.
- **Sync:** a connector contract, a GET-only source HTTP client with rate budgets, a Postgres job queue with fair lanes, a scheduler, 24-month backfill with resume, and hourly incremental syncs from a high-water mark. The MOCO and TeamOS connectors are live in the worker (AIAD-270). The outbox dispatcher and the TeamOS index handler are built but not wired, so they do not run yet (AIAD-276, Sprint 2). The Jira connector is built but off. The MOCO scope is now users, absences and time entries, with a per-tenant area config (Management, 2026-11-30).
- **Metrics and widgets:** curated views for hours and billable ratio, versioned metric definitions with Management approval, a widget spec with a JSON Schema, a renderer (KPI, line, bar, table) and a query compiler (`POST /api/query`) with allowlists.
- **AI:** only the provider-agnostic model layer (OpenAI EU projects, Azure OpenAI EU as fallback). There is no agent, chat or upload code yet.

## What changed and why
| PR | Item | Requirement IDs | What changed | Why | Risk |
| --- | --- | --- | --- | --- | --- |
| #6 | planning | all (plan) | Phase 3 plan, 131 items AIAD-99 to AIAD-229, briefs, Gate 3 pack, Gate 2 record | Gate 3 | high |
| #7 | AIAD-230 | REQ-047, REQ-077, REQ-079 | Fixes for the open PR #6 review findings | Review follow-up | high |
| #8 | AIAD-99 | REQ-064 | ADR-014 proposed: Tech Lead approval on GitHub Free | No branch protection or bot account on GitHub Free | high |
| #9 | AIAD-231 | none (decisions) | ADR-014 accepted; PR #8 review fixes | Close the approval rule | high |
| #10 | AIAD-231 | none | PR #9 round 3 review fixes | Review follow-up | high |
| #11 | AIAD-233 | none (process) | Remaining ADR-014 rule edits in CLAUDE.md, skills and commands | Apply ADR-014 | high |
| #12 | AIAD-233 | none | PR #11 review nits; close AIAD-233 | Review follow-up | high |
| #13 | AIAD-104 | REQ-062 | Backend scaffold: package `aiad`, `GET /health` | Walking skeleton | high |
| #14 | AIAD-105 | REQ-083, REQ-076 | Frontend scaffold: React app shell, English UI | Walking skeleton | high |
| #15 | AIAD-107 | REQ-079, REQ-078, REQ-070, REQ-064 | AI usage policy and PRD aligned with the accepted ADRs | Docs match decisions | high |
| #17 | AIAD-108 | REQ-084, REQ-070, REQ-068, REQ-062 | `deploy/compose.yaml`, `.env.example`, deploy README | Run the stack on the VM | high |
| #18 | AIAD-234 | REQ-076, REQ-078, REQ-079, REQ-083 | Tech Lead decisions on AIAD-234 and REQ-076 (no consent, shared VM, 1280 px + Reflow ADR) | Record decisions | high |
| #16 | AIAD-106 | REQ-070, REQ-078, REQ-066 | CI: stack lint, tests, coverage gate, secret scan, audits | Merge gate | high |
| #26 | AIAD-235 | REQ-079 | Stop committing the generated board; bookkeeping for #16 to #18 | Fewer merge conflicts | high |
| #27 | AIAD-236 | none (CI) | Dependabot: runtime major upgrades stay under review | Avoid unreviewed major bumps | high |
| #28 | AIAD-110 | REQ-084, REQ-062, REQ-041 | Forced-command deploy script for the VM | ADR-011 deploy contract | high |
| #29 | AIAD-114 | REQ-066, REQ-067, REQ-016 | DB roles, schemas, `set_config` revoke (migration 0001) | Tenant isolation base | high |
| #30 | AIAD-114 | — | Follow-ups after #28 and #29 | Review follow-up | high |
| #31 | AIAD-109 | REQ-084 | CI check of `deploy/compose.yaml` and deploy scripts | Catch broken deploy config | high |
| #32 | AIAD-111 | REQ-084, REQ-041, REQ-062 | Deploy Dev and Staging over the SSH forced command | Automatic Dev/Staging deploys | high |
| #33 | AIAD-237 | none (CI) | Hold ESLint 10 in Dependabot | Plugin not ready | high |
| #35 | AIAD-238 | REQ-084 | Deploy timeouts; `development` guard on promote-staging | Safer deploys | high |
| #34 | — | — | Dependabot: GitHub Actions group (10 updates) | Dependency upkeep | high |
| #36 | — | — | Dependabot: frontend npm minor/patch | Dependency upkeep | — |
| #37 | — | — | Dependabot: backend uv minor/patch | Dependency upkeep | — |
| #41 | AIAD-239 | none (CI) | Hold TypeScript 7 in Dependabot | typescript-eslint not ready | high |
| #39 | AIAD-238 | — | Close AIAD-237 and AIAD-238 with evidence | Bookkeeping | low |
| #40 | AIAD-113 | REQ-062, REQ-068, REQ-035 | Walking skeleton browser → web → api → db on Dev | Prove the path end to end | high |
| #43 | AIAD-144 | REQ-079, REQ-059 | Dev and Staging on OpenAI EU projects (ADR-005 amendment) | EU-only AI processing | high |
| #44 | AIAD-113 | — | Review follow-ups; close AIAD-113 and AIAD-239 | Review follow-up | high |
| #46 | AIAD-121 | REQ-070, REQ-077 | Structured JSON logging, request IDs, redaction | Observability without PII in logs | high |
| #45 | AIAD-115 | REQ-066 | Tenant, user and roles set per transaction | RLS context | high |
| #47 | AIAD-116 | REQ-051, REQ-016, REQ-066, REQ-085 | App tenant, group map, user and session tables with RLS (0002) | Auth and tenancy data | high |
| #49 | AIAD-246 | — | `backlog.mjs promote`; `done` for risk:high; review hint at sprint end | Process fix | medium |
| #48 | AIAD-144 | REQ-079, REQ-059 | Provider-agnostic model layer (OpenAI, Azure OpenAI) | Switchable AI provider | high |
| #54 | AIAD-248 | — | Audit exception for picomatch until 2026-12-18; minimatch fix | Advisory without a patched version | medium |
| #50 | AIAD-146 | REQ-024, REQ-034 | Versioned widget spec, JSON Schema, validate endpoint | One spec for all widgets (ADR-012) | low |
| #53 | AIAD-242..245 | — | Briefs for AIAD-242 to AIAD-245 | Plan follow-ups | low |
| #51 | AIAD-117 | REQ-016, REQ-066, REQ-053, REQ-077 | Core people, time and finance tables with RLS (0003) | Canonical model | high |
| #52 | AIAD-232 | none | Record that the review job uses base-branch hooks | Review job safety | high |
| #67 | — | — | Skip the Claude review job on Dependabot PRs | CI minutes | high |
| #68 | — | — | Dependabot: frontend npm group (7 updates) | Dependency upkeep | — |
| #69 | — | — | Dependabot: backend uv group (4 updates) | Dependency upkeep | — |
| #56 | AIAD-245 | REQ-070, REQ-077 | Remaining log redaction gaps closed | No PII in logs | high |
| #66 | AIAD-112 | REQ-070, REQ-084 | Entra and session values on Dev and Staging recorded | IT Ops hand-off | low |
| #55 | AIAD-148 | REQ-024, REQ-076 | `WidgetRenderer` for KPI, line, bar, table | Render widgets from the spec | low |
| #60 | AIAD-249, 250 | — | Brief AIAD-249; new item AIAD-250 (CI minutes) | Plan follow-ups | low |
| #59 | AIAD-118 | REQ-016, REQ-021, REQ-066, REQ-077 | `raw.record`, core CRM, issue, document, dataset, link tables (0004) | Canonical model | high |
| #63 | AIAD-122 | REQ-050, REQ-068, REQ-052 | Session foundation, session lookup functions, 401 guard (0005) | Auth | high |
| #73 | AIAD-254 | none (build fix) | Migration 0005 chained after 0004 | Two Alembic heads broke migrate | high |
| #74 | — | — | Sprint 1 token spend 2026-11-19 to 11-23 | Budget tracking | low |
| #71 | AIAD-119 | REQ-078, REQ-066, REQ-077 | Synthetic data generator, `aiad seed-synthetic` | No real data in tests (ADR-008) | low |
| #62 | AIAD-251 | none (image) | Frontend runtime image on nginx mainline 1.31; ADR-016 | CVE fix in the base image | high |
| #64 | AIAD-253 | REQ-050, REQ-068, REQ-052 | MSAL login and callback routes for Entra ID | Auth | high |
| #72 | AIAD-123 | REQ-050, REQ-068 | Logout, session expiry, CSRF double-submit with Origin check (0006) | Auth | high |
| #61 | AIAD-242 | REQ-062, REQ-068, REQ-084 | `skeleton.spec.ts` against a Compose stack in CI | End-to-end check in CI | high |
| #81 | AIAD-243 | REQ-070 | `X-Request-ID` set by nginx on API locations | Trace requests | high |
| #79 | AIAD-124 | REQ-052, REQ-051 | Roles from Entra groups, `/api/me`, tenant switch, group-map CLI (0007) | Authorization | high |
| #70 | AIAD-250 | none (CI) | Fewer GitHub Actions minutes | CI cost | high |
| #84 | AIAD-120 | REQ-066, REQ-067, REQ-016, REQ-085, REQ-055 | Tenant isolation test suite | Prove RLS | high |
| #83 | AIAD-126 | REQ-050, REQ-051, REQ-052, REQ-054 | Login redirect, no-access page, tenant switch, sign-out (frontend) | Auth UI | high |
| #82 | AIAD-125 | REQ-053 | Route role guards; Admin-only users get 403 on data APIs | Authorization | high |
| #85 | — | — | Sprint 1 token spend to 2026-11-24 | Budget tracking | low |
| #80 | AIAD-127 | REQ-001, REQ-077, REQ-016 | Connector contract, allowlisted raw writer, sync tables (0008) | One contract for all sources | high |
| #77 | — | — | Dependabot: coverage 7.17.4 | Dependency upkeep | — |
| #78 | — | — | Dependabot: jest-dom 8 | Dependency upkeep | — |
| #86 | AIAD-255 | none (CI) | Ignore actions/checkout major updates | Dependency policy | low |
| #87 | AIAD-258 | REQ-052 | Group-map command with the deployed `IMAGE_TAG`; group names `AIAD-<Tenant>-<Role>` | Runbook | low |
| #88 | — | — | Dependabot: setup-uv 10.4.0 | Dependency upkeep | — |
| #89 | AIAD-130 | REQ-011, REQ-067, REQ-002 | Source HTTP client: GET only, rate budgets, 429 handling (0009) | Read-only, polite sources | high |
| #90 | AIAD-249 | none (CI) | Remove the picomatch audit exception | Advisory fixed upstream | high |
| #91 | AIAD-128 | REQ-012, REQ-008, REQ-001 | Postgres job queue, fair lanes, lease fence (0010) | Sync jobs (ADR-007) | high |
| #92 | AIAD-131 | REQ-002, REQ-070 | Encrypted source credentials; Admin credential and test-connection API (0011) | Store keys safely | high |
| #93 | AIAD-128 | REQ-012, REQ-008, REQ-001 | Worker loop, scheduler, entry point | Run the queue | medium |
| #97 | AIAD-256 | REQ-024 | echarts 6; REQ-024 snapshots updated | Dependency major | medium |
| #96 | AIAD-129 | REQ-001, REQ-016, REQ-021 | Transactional outbox and dispatcher (0012) | Reliable follow-up events | high |
| #98 | AIAD-261 | — | Brief: reject `# secret` placeholder values | Compose env-file quirk | low |
| #99 | AIAD-260 | REQ-052 | REQ-052 group names; draft ADR-004 amendment | Align naming | low |
| #101 | AIAD-261 | REQ-070, REQ-068 | Reject `#` placeholder secrets; CI-only e2e secrets | A placeholder became a secret value | high |
| #100 | AIAD-135 | REQ-057, REQ-005, REQ-021 | `app.excluded_page` and Admin excluded-pages API (0013) | Skip private TeamOS pages | high |
| #102 | AIAD-140 | REQ-019, REQ-066, REQ-071 | Curated utilization, billable ratio, budget burn, `agg_hours_daily` (0014) | Metrics on curated views | high |
| #104 | — | — | Dependabot: react-query 5.108.3 | Dependency upkeep | — |
| #105 | AIAD-262 | — | Brief: drop `app.excluded_page.title` | Data minimisation | low |
| #103 | AIAD-244 | REQ-070, REQ-077 | Request ID carried into the worker and jobs (0015) | Trace jobs | high |
| #106 | AIAD-142 | REQ-020, REQ-019 | Versioned metric definitions, Management approval, draft label (0016) | Trusted metrics | high |
| #108 | AIAD-143 | REQ-020 | Metrics screen: definition, version, status, approve | Approval UI | low |
| #107 | AIAD-262 | REQ-077, REQ-057 | Drop `excluded_page.title`; API refuses titles (0017) | Do not store page titles | high |
| #109 | AIAD-102 | REQ-002..006 | Unblock MOCO, Jira, TeamOS sync tasks (synthetic fixtures) | Tech Lead decision 2026-11-26 | low |
| #111 | AIAD-134 | REQ-004, REQ-010, REQ-077 | Jira issues, sprints, status changes; never TAL | Jira source (built, off) | high |
| #110 | AIAD-132 | REQ-003, REQ-077, REQ-007, REQ-008 | MOCO people, contracts, absences, time entries | MOCO source | high |
| #112 | — | — | Measured Sprint 1 tokens; sprint cap 60M | Budget | low |
| #113 | AIAD-133 | REQ-003, REQ-053 | MOCO clients, projects, budgets, invoices, billing, cost rates | MOCO finance (later turned off by AIAD-266) | high |
| #115 | AIAD-137 | REQ-007, REQ-012, REQ-011 | 24-month backfills on the low lane with resume; manual sync trigger (0018) | History load | medium |
| #114 | AIAD-136 | REQ-005, REQ-057, REQ-077 | TeamOS projects database and client pages; excluded pages skipped | TeamOS source | high |
| #116 | AIAD-139 | REQ-018 | People matching across Entra, MOCO, Jira by email; overrides (0019) | One person per human | high |
| #118 | — | REQ-003, REQ-086 | MOCO sync scope narrowed; Sprint 1 re-planned | Management decision 2026-11-30 | low |
| #119 | — | — | Sprint 1 token cap 80M, pause 64M | Finish Sprint 1 | high |
| #124 | — | — | cross-spawn 7.1.2 (GHSA-ghv9-86vm-4v8m) | Audit was red on all PRs | low |
| #122 | AIAD-138 | REQ-008, REQ-075, REQ-015 | Hourly incremental syncs; first poll at worker start | Freshness | low |
| #120 | AIAD-266 | REQ-086, REQ-003, REQ-077 | MOCO sync: users, absences, time entries only; per-tenant area config | Narrowed scope | high |
| #121 | AIAD-263 | REQ-020 | Approver name on the metrics screen | Review follow-up of #108 | high |
| #123 | AIAD-145 | REQ-021, REQ-057, REQ-009 | TeamOS index pipeline with update and delete on change | Knowledge index | high |
| #125 | AIAD-147 | REQ-024, REQ-027, REQ-071, REQ-036 | `POST /api/query`: compile widget queries to SQL with allowlists, batching, ETag | Dashboards read curated data safely | high |
| #126 | AIAD-268 | REQ-003, REQ-077 | Keep the MOCO user role on the person (0020) | OQ-45 | high |
| #127 | AIAD-267 | REQ-086 | `aiad moco-areas` CLI | Set the area config | high |
| #128 | AIAD-269 | REQ-008, REQ-075, REQ-015 | Incremental `since` = high-water mark of the last successful chain − 10 min | Fix of the #122 cursor finding | medium |
| #129 | AIAD-270 | REQ-007, REQ-008, REQ-075, REQ-086, REQ-057, REQ-011 | Sync worker wired with per-source connector factories | Connectors run in the worker | high |
| #130 | AIAD-271..275 | — | Briefs for the AIAD-270 follow-ups | Plan follow-ups | low |
| #131 | AIAD-252 | none (image) | `apk upgrade brotli-libs` layer; CVE-2026-111497 exception ended | Critical CVE before 2026-12-18 | high |
| #132 | — | — | Tracker: AIAD-276 to 278, AIAD-141 to Sprint 2 | Bookkeeping | low |

"—" in the Risk column: Dependabot PRs without a risk label.

## Architecture now
```mermaid
flowchart LR
  classDef new fill:#e6f4ea,stroke:#2e7d32
  classDef off fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:4 3
  BROWSER["Browser"] -- HTTPS --> WEB
  subgraph VM["EU VM, Docker Compose per environment"]
    WEB["web (nginx 1.31 + brotli fix)<br/>React shell, login, tenant switch,<br/>metrics screen, WidgetRenderer"]:::new
    API["api (FastAPI BFF)<br/>/health, /api/auth/*, /api/me,<br/>/api/metrics, /api/query, /api/widgets/validate,<br/>/api/admin: credentials, excluded pages,<br/>people overrides, sync trigger"]:::new
    WRK["worker<br/>job queue (fair lanes), scheduler (hourly),<br/>backfill + resume, connector factories,<br/>aggregate refresh, people match"]:::new
    OBX["outbox dispatcher + TeamOS index handler<br/>(built, not wired: AIAD-276)"]:::off
    DB[("db: PostgreSQL 16 + pgvector<br/>raw · core · curated · app, RLS<br/>migrations 0001–0020")]:::new
    AGENT["AI agent, chat, uploads,<br/>dashboards (not built yet)"]:::off
  end
  WEB -- "/api/*" --> API
  API --> DB
  WRK --> DB
  WRK -. "after AIAD-276" .-> OBX
  API -- "OIDC code flow + PKCE" --> ENTRA["Entra ID"]
  WRK -- "GET only, rate budgets" --> MOCO["MOCO<br/>users, absences, time entries"]:::new
  WRK -- "GET only" --> NOTION["TeamOS (Notion)"]:::new
  WRK -. "connector built, off" .-> JIRA["Jira"]:::off
  API -. "model layer only" .-> OAI["OpenAI EU endpoint<br/>(Azure OpenAI EU fallback)"]
  HS["HubSpot"]:::off
```
Green = built or changed in Sprint 1. Grey dashed = planned, off, or not built.

Changes since last review (first review, so everything since Gate 3):
- **Components:** `api`, `worker`, `web` and `db` exist and deploy to Dev on every merge. The worker runs the MOCO and TeamOS connectors. The outbox dispatcher and the TeamOS index handler are built but not wired (AIAD-276). The AI agent, chat, uploads and dashboards are not built.
- **Endpoints:** `/health`, `/api/auth/login|callback|logout`, `/api/me`, tenant switch, `/api/metrics` (list, versions, approve), `POST /api/query`, widget spec validation, Admin connector credentials and test connection, Admin TeamOS excluded pages, people-matching overrides, manual sync trigger.
- **Data model:** migrations 0001 to 0020: roles and schemas, app tenancy and sessions, core people/time/finance, raw and core CRM/issue/document tables, sync tables, source budgets, job queue, connector credentials, outbox, excluded pages (title dropped), curated hours, request ID on jobs, metric definitions, sync run counts, people matching, MOCO person role.
- **Integrations:** Entra ID login. MOCO (narrowed scope, per-tenant area config, `aiad moco-areas` CLI). TeamOS. Jira built but off. OpenAI EU projects through the model layer.
- **CLI:** `aiad tenant-groups`, `aiad seed-synthetic`, `aiad excluded-pages import`, `aiad moco-areas`.

**Code vs `docs/architecture.md`:** the document is mostly current (§5.0 connector config keys and §5.1 MOCO area config were updated in Sprint 1). Two points do not match:
1. The context diagram (§1.1) still labels the AI provider "OpenAI API (standard endpoint; EU endpoint or Azure OpenAI EU by configuration)". Since the ADR-005 amendment (2026-11-16) the EU endpoint is required in every environment, as §7 and §12 already say.
2. The container diagram (§1.2) shows the worker with "connectors, index, outbox". The outbox dispatcher and the TeamOS index handler (`make_index_handler`, `backend/src/aiad/knowledge/index_job.py`) exist, but they are not wired. No code calls `outbox.publish()` (`backend/src/aiad/sync/outbox.py`). `build_registry` (`backend/src/aiad/worker.py`) does not register `index.update` or `link.suggest`. `build_scheduler` (`backend/src/aiad/sync/scheduler.py`) starts the dispatch only when every route in `ROUTES` has a handler, so the dispatch never starts. Thus the TeamOS index does not run on real data yet. AIAD-276 (Sprint 2) tracks this. The diagram should show it as planned until AIAD-276 merges.

**Request to the solution-architect:** update the §1.1 OpenAI label and mark the worker's index/outbox path in §1.2 as pending AIAD-276.

## New ADRs
- **ADR-014** Tech Lead approval on GitHub Free (proposed 2026-11-11 in PR #8, accepted in PR #9): GitHub Free has no branch protection and agents use the Tech Lead's account, so the Tech Lead's own merge is the approval of a `risk:high` PR.
- **ADR-015** WCAG Reflow exception (2026-11-12): the app supports desktop widths of 1280 px and more. Reflow at 320 px (WCAG 1.4.10) is a recorded exception.
- **ADR-016** nginx mainline and brotli exception (2026-11-24): the frontend image moves to nginx mainline 1.31. The brotli-libs CVE-2026-111497 had a time-limited exception, which PR #131 (AIAD-252) ended with an `apk upgrade` layer.
- Amendments in the period: ADR-005 amendment (OpenAI EU projects in every environment, PR #43, 2026-11-16) and a draft ADR-004 amendment (group names `AIAD-<Tenant>-<Role>`, PR #99, awaits the Tech Lead's signature).

## Requirement coverage
`node scripts/trace.mjs --phase 4`: **86 requirements, 45 ok, 41 with gaps.** Every requirement has a design element and at least one task. All 41 gaps are **tests only**. This is expected while the build is in progress.
- **Covered in Sprint 1:** connector contract and sources (REQ-001 to REQ-005, REQ-007 to REQ-009), auth and roles (REQ-050 to REQ-055), tenant isolation (REQ-066, REQ-067, REQ-085), metrics (REQ-019, REQ-020, REQ-024, REQ-027), logging and secrets (REQ-068, REQ-070), data minimisation (REQ-077, REQ-078), EU and provider switch (REQ-079), environments (REQ-084), MOCO areas (REQ-086).
- **Gaps by area:** dashboards and widgets (REQ-025, REQ-026, REQ-028 to REQ-033); AI chat and agent (REQ-035, REQ-037 to REQ-040, REQ-042, REQ-043, REQ-069, REQ-072, REQ-080, REQ-081); uploads (REQ-046 to REQ-049); knowledge search (REQ-022, REQ-023); sync UI and webhooks (REQ-013, REQ-014, REQ-017, REQ-058); later sources (REQ-006 HubSpot, REQ-044 Claude, REQ-045 GitHub); admin and caps (REQ-056, REQ-060); operations and release (REQ-061, REQ-063 to REQ-065, REQ-073, REQ-074, REQ-082).
- **Tool note:** the trace lists `__pycache__/*.pyc` files as tests. Each affected requirement also has a real `.py` test, so no status is wrong today, but `scripts/trace.mjs` should skip `__pycache__`.

## PRs for the Tech Lead to read
Rule: every `risk:high` PR (74), plus every 5th of the other 36 PRs in merge order (7). That is 81 PRs. You merged every `risk:high` PR yourself (ADR-014), so you have seen them once already.

**Start here (the ten that shape the system most):** #84, #45, #72, #79, #80, #91, #96, #125, #129, #120.

### risk:high
- [ ] #6 Phase 3 plan and Gate 3 pack — gate record; look at the sprint plan and the risk labels.
- [ ] #7 AIAD-230 PR #6 review fixes — check that the findings closed.
- [ ] #8 ADR-014 proposal — the approval rule you work under.
- [ ] #9 ADR-014 accepted — final wording of the rule.
- [ ] #10 PR #9 round 3 fixes — small; confirm the closing edits.
- [ ] #11 AIAD-233 ADR-014 rule edits — CLAUDE.md and skill changes that agents follow.
- [ ] #12 AIAD-233 nits — small; skim.
- [ ] #13 AIAD-104 backend scaffold — package layout and `/health`.
- [ ] #14 AIAD-105 frontend scaffold — app shell, routing, lint config.
- [ ] #15 AIAD-107 policy and PRD alignment — what the AI usage policy now allows.
- [ ] #17 AIAD-108 Compose and `.env.example` — networks (internal, egress, app) and secrets.
- [ ] #18 AIAD-234 decisions — consent, shared VM, 1280 px.
- [ ] #16 AIAD-106 CI checks — what blocks a merge (coverage gate, secret scan, audits).
- [ ] #26 AIAD-235 board not committed — tracker workflow change.
- [ ] #27 AIAD-236 Dependabot pins — which upgrades stay manual.
- [ ] #28 AIAD-110 forced-command deploy script — input validation of `deploy <sha>`.
- [ ] #29 AIAD-114 roles and schemas — the role grants and the `set_config` revoke.
- [ ] #30 AIAD-114 follow-ups — small.
- [ ] #31 AIAD-109 compose config check — what CI checks in `deploy/`.
- [ ] #32 AIAD-111 Dev/Staging deploy workflows — SSH key use and the environment split.
- [ ] #33 AIAD-237 ESLint 10 hold — small.
- [ ] #35 AIAD-238 deploy timeouts and guard — the `development` guard on promote-staging.
- [ ] #34 Dependabot Actions group — pinned action SHAs.
- [ ] #41 AIAD-239 TypeScript 7 hold — small.
- [ ] #40 AIAD-113 walking skeleton — the end-to-end request path.
- [ ] #43 AIAD-144 OpenAI EU projects — environment values, `OPENAI_BASE_URL`.
- [ ] #44 AIAD-113 follow-ups — small.
- [ ] #46 AIAD-121 logging and redaction — the redaction list; request ID handling.
- [ ] #45 AIAD-115 tenant context per transaction — how `SET LOCAL` keeps RLS per transaction; pool safety.
- [ ] #47 AIAD-116 app tenancy tables — RLS policies, NULLIF + CHECK on tenant.
- [ ] #48 AIAD-144 model layer — the provider interface; `store=false`.
- [ ] #51 AIAD-117 core people/time/finance — RLS on per-person data; finance policies.
- [ ] #52 AIAD-232 review job hooks — small.
- [ ] #67 skip Claude review on Dependabot — confirm only Dependabot is skipped.
- [ ] #56 AIAD-245 redaction gaps — the newly redacted fields.
- [ ] #59 AIAD-118 raw and core CRM/issue/doc tables — `raw.record` access.
- [ ] #63 AIAD-122 session foundation — session lookup functions and the 401 guard.
- [ ] #73 AIAD-254 Alembic single head — small; migration chain.
- [ ] #62 AIAD-251 nginx 1.31 and ADR-016 — image pin and the exception.
- [ ] #64 AIAD-253 MSAL login/callback — state, nonce, PKCE, `returnTo` check.
- [ ] #72 AIAD-123 logout, expiry, CSRF — CSRF double-submit and the Origin check.
- [ ] #61 AIAD-242 Compose e2e job — which secrets CI uses.
- [ ] #81 AIAD-243 nginx request ID — small.
- [ ] #79 AIAD-124 roles from Entra groups — group → (tenant, role) mapping; tenant switch.
- [ ] #70 AIAD-250 CI minutes — check no required check was dropped.
- [ ] #84 AIAD-120 tenant isolation suite — what the suite proves and what it does not.
- [ ] #83 AIAD-126 login UI and tenant switch — redirect handling.
- [ ] #82 AIAD-125 route role guards — 403 for Admin-only users on data APIs.
- [ ] #80 AIAD-127 connector contract and raw writer — the allowlist of stored fields.
- [ ] #89 AIAD-130 source HTTP client — GET-only enforcement, domain allowlist (SSRF), 429 handling.
- [ ] #90 AIAD-249 remove picomatch exception — small.
- [ ] #91 AIAD-128 job queue — fair lanes and the lease fence.
- [ ] #92 AIAD-131 encrypted credentials — AES-GCM key handling; the test-connection call.
- [ ] #96 AIAD-129 outbox and dispatcher — delivery guarantees; note that nothing publishes yet (AIAD-276).
- [ ] #101 AIAD-261 placeholder secrets — the `#` check in deploy.
- [ ] #100 AIAD-135 excluded pages API — Admin-only writes.
- [ ] #102 AIAD-140 curated utilization and burn — metric SQL and the grants on `curated`.
- [ ] #103 AIAD-244 request ID into jobs — small.
- [ ] #106 AIAD-142 metric definitions — the approval flow and the draft label.
- [ ] #107 AIAD-262 drop excluded page title — migration 0017 data drop.
- [ ] #111 AIAD-134 Jira sync — TAL exclusion in code; the connector is off.
- [ ] #110 AIAD-132 MOCO people/time — absences stored as "absent" only.
- [ ] #113 AIAD-133 MOCO finance — field names were guesses; mostly off after AIAD-266.
- [ ] #114 AIAD-136 TeamOS connector — excluded pages and their children skipped.
- [ ] #116 AIAD-139 people matching — email matching and manual overrides.
- [ ] #119 Sprint 1 cap 80M — budget record.
- [ ] #120 AIAD-266 MOCO scope restriction — the area config; reconciliation never reads an off area as deleted.
- [ ] #121 AIAD-263 approver name — small.
- [ ] #123 AIAD-145 TeamOS index pipeline — update/delete on change; not triggered yet.
- [ ] #125 AIAD-147 query compiler — parameterised SQL, allowlists, ETag key, draft status lookup.
- [ ] #126 AIAD-268 MOCO user role — small; migration 0020.
- [ ] #127 AIAD-267 moco-areas CLI — runs as `aiad_owner` (BYPASSRLS).
- [ ] #129 AIAD-270 sync worker wiring — connector factories; the follow-ups AIAD-271 to 275.
- [ ] #131 AIAD-252 brotli upgrade layer — `USER root` step and the version check.

### Every 5th of the other PRs
- [ ] #54 AIAD-248 audit exception — sample; the exception logic in `scripts/audit-gate.mjs`.
- [ ] #66 AIAD-112 Entra values — sample; one-line docs change.
- [ ] #85 token spend 2026-11-24 — sample; metrics row.
- [ ] #88 Dependabot setup-uv — sample; action bump.
- [ ] #104 Dependabot react-query — sample; patch bump.
- [ ] #115 AIAD-137 backfill and resume — sample; checkpoint resume and the manual trigger.
- [ ] #130 AIAD-271..275 briefs — sample; scope of the Sprint 2 follow-ups.

## Notes
- **Rework this sprint (PRs reopened or follow-up fixes): 13.** No PR was reopened. Follow-up fix PRs: #7, #9, #10, #12 (review fixes on planning and ADR-014 PRs), #30, #44 (merge follow-ups), #56 (redaction gaps after #46), #73 (two Alembic heads after #63), #81 (request ID after #46), #101 (placeholder secrets), #107 (drop the stored page title after #100), #121 (approver name after #108), #128 (stale cursor after #122). Open follow-ups from #129: AIAD-271 to AIAD-275, AIAD-276, AIAD-278.
- **Tech Lead interventions logged in `docs/metrics.md`: 0 Sprint 1 rows before this review.** The Sprint 1 decisions were recorded in gate files, briefs and PRs, but not in the metrics table. This review adds 8 rows for the main ones (2026-11-16 to 2026-12-01). It also adds the Sprint 1 DORA, PR size and token rows.
- **Budget:** Sprint 1 passed the original 17M cap on 2026-11-24. The Tech Lead raised it to 60M and then to 80M (2026-11-30). Sprint 1 ended at ≈50.9M, about 64% of 80M. Sprints 2 and 3 keep 60M.
- **PR size:** 110 PRs, median 265 changed lines, 41 PRs over 400 lines (mostly migrations with tests and the planning PR).
- **Deploys:** Dev (`deploy-dev.yml`) 95 successful, 12 failed and 3 cancelled runs. Staging (`promote-staging.yml`) 11 successful, 3 failed (2026-11-18 to 2026-11-20) and 1 skipped run.
- **Carry to Sprint 2:** AIAD-141, 271 to 274, 276, 278. AIAD-275 in Sprint 3, AIAD-277 in the backlog. The reviewer asked that no release PR go to `main` before AIAD-278 (CI image scan) is in the backlog. PR #132 put it there, so a release PR is now allowed.
- **Housekeeping:** stale worktrees under `.worktrees/` (269, 270, 252, briefs, chore) can be removed.
