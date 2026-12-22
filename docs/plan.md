# Delivery plan: AI Powered Analytical Dashboard (AIAD)

- **Author:** planner, 2026-11-10; re-plan for the MOCO scope on 2026-11-30 (§12). **Status:** proposed, for Gate 3 (Plan).
- **Inputs:** `docs/requirements.md` (REQ-001 to REQ-085), `docs/architecture.md`, ADR-001 to ADR-013 (accepted), `project/decisions/gate-2.md` (decisions 1–14).
- **Work items:** tasks AIAD-99 to AIAD-236 in `docs/backlog/items/` (board: `node scripts/backlog.mjs render`, or the CI job summary; AIAD-235). Each task has a brief in `docs/tasks/<KEY>.md`.
- **Sprint field:** the markdown tracker has no sprint field. Each task has the label `sprint-0`, `sprint-1`, `sprint-2` or `sprint-3`, and a `rank` of `<sprint> × 1000 + order`. Query a sprint with `node scripts/backlog.mjs list --label sprint-1`.
- **External items:** label `external`. They are actions of the Tech Lead, IT Operations or management, not agent work. They stay in `backlog` until the owner confirms. Then the Orchestrator moves them to `done`.

## 1. Summary

| Group | Agent tasks | External items | risk:high | risk:medium | risk:low |
| --- | --- | --- | --- | --- | --- |
| Sprint 0 (before Sprint 1) | 0 | 5 | 5 | 0 | 0 |
| Sprint 1: foundation | 76 | 6 | 68 | 5 | 9 |
| Sprint 2: AI chat and dashboards | 50 | 1 | 29 | 10 | 12 |
| Sprint 3: uploads, admin, release readiness | 36 | 4 | 18 | 7 | 15 |
| **Total** | **162** | **16** | **120** | **22** | **36** |

Counts after AIAD-230 (2026-11-11). AIAD-144, AIAD-147, AIAD-193, AIAD-194 and AIAD-197 moved from risk:medium to risk:high, and AIAD-230 (risk:high, because its PR also closes AIAD-103) was added. The approved Gate 3 pack shows the counts at approval (131 items; 79 high, 21 medium, 31 low). AIAD-231 (docs), AIAD-232 (devops) and AIAD-233 (docs), all Sprint 1 and risk:high, were added after the PR #8 merge. AIAD-234 (external, Tech Lead, risk:high) was added by the AIAD-107 review, and AIAD-107 became risk:high (PR #15 review). AIAD-235 and AIAD-236 (devops, risk:high) were added after PR #16 (Tech Lead, 2026-11-12). Recount from `docs/backlog/items` on 2026-12-01 (PR #143): every item with a `sprint-<n>` label, done items included; `external` items count as external, all others as agent tasks. The counts include follow-up items created during the sprints. The §11 order tables list the planned tasks and some later items; follow-up items that are not listed there are ordered by their `rank` in the backlog.

Lanes (agent tasks, recount 2026-12-01): Sprint 1 backend 42, devops 21, frontend 5, docs 6, qa 2. Sprint 2 backend 34, frontend 11, qa 3, devops 2. Sprint 3 backend 18, frontend 10, qa 3, docs 3, devops 2.

Estimates follow the `estimate-task` skill: S (< 2 h, < 150 lines) and M (half a day to one day, < 400 lines). No task is L.

## 2. Milestones

| Milestone | Content | Exit check |
| --- | --- | --- |
| M0 Ready to build | Gate 3 approved; Sprint 0 external items done (Dev/Staging host base, Entra, source accounts, OpenAI key; agent credentials per ADR-014 later, see exit check) | All `sprint-0` items `done`, except AIAD-99 (due before any Production secret is added; Tech Lead 2026-12-15, `gate-3.md` note) |
| M1 Walking skeleton on Dev | Repo, CI, SBOM, Compose, deploy script, deploy workflows, AIAD-113 | Browser → `web` → `api` → `db` on Dev; JSON deploy summary `"health":"ok"` |
| M2 Data foundation | Roles, RLS, isolation suite, login and roles, MOCO/Jira/TeamOS sync with backfill, people matching, curated views, metric approval, TeamOS index, widget renderer | Isolation suite green; first real Code Invention backfill on Dev; COO approves metrics (AIAD-150) |
| M3 AI chat | Agent with tools, SSE chat, audit log, caps, evaluation on every deploy, widget proposals, prebuilt dashboards, Client 360 | Synthetic evaluation set >= 90% on Staging (AIAD-174) |
| M4 Release candidate | Uploads, admin screens, onboarding checklist, retention, alerts, backups, `deploy-prod.yml`, performance and security checks, documentation | Gate 4 pack: QA report, SBOM, security review without open high/critical findings, COO sign-off |

## 3. Sprint goals

- **Sprint 0 (before Sprint 1).** The Tech Lead and IT Operations prepare what the agents cannot do: the Dev and Staging host base (Gate 2 decision 3, OQ-41), the Entra app registration and groups, the read-only source accounts, and the OpenAI API project and key (Gate 2 decision 9; changed 2026-11-16: an OpenAI EU project and key per environment, ADR-005 amendment). The agent credentials for PRs (AIAD-99; OQ-31, no bot account, scope per ADR-014) are due later, before any Production secret is added (Tech Lead 2026-12-15).
- **Sprint 1: foundation.** Order inside the sprint: (1) repo, CI and SBOM set-up (AIAD-104, AIAD-105, AIAD-106); (2) Dev environment deploy (AIAD-108 to AIAD-112); (3) the walking skeleton (AIAD-113); then the database and RLS foundation, login and roles, the sync core and the MOCO, Jira and TeamOS connectors with backfill, people matching, curated views and metric approval, the TeamOS index, and the widget spec, query compiler and renderer. The docs-alignment task AIAD-107 (Gate 2 decision 13) and the PR #6 follow-up task AIAD-230 run in parallel from day 1.
- **Sprint 2: AI chat and dashboards.** The LangGraph agent with metric, SQL, knowledge and live-lookup tools, the SSE chat panel with sources, the audit log, the caps guard, the evaluation harness on every deploy, AI widget proposals with approval, dashboards CRUD with the grid, filters, the Management Overview, Capacity and Delivery, and Client 360. HubSpot, reconciliation, link suggestions and the never-store scan complete the data side. The Claude and GitHub connectors (Could) run only after the Tech Lead's go decision (AIAD-188).
- **Sprint 3: uploads, admin and release readiness.** Uploads and datasets, admin screens (connectors, sync overview, excluded pages, audit, AI usage and caps), onboarding checklist, retention, alerts, freshness report, projects at risk, KPI comparison, tables and drill-down, the management evaluation set, webhooks (Could, cut first), `deploy-prod.yml` with the actor guard and the backup script before Gate 4, performance, accessibility and security checks, and the documentation pack.

## 4. Parallel lanes

Agents work in parallel lanes. A task starts when all its dependencies are `done`. Suggested lanes per sprint:

| Lane | Sprint 1 | Sprint 2 | Sprint 3 |
| --- | --- | --- | --- |
| devops | AIAD-106, 108, 109, 110, 111, 113 (then supports) | AIAD-174 | AIAD-214, 215 |
| backend A (data) | AIAD-114, 115, 116, 117, 118, 127, 128, 129, 130, 132, 133, 134, 135, 136, 137, 138, 266, 267, 268, 269, 270 | AIAD-152, 153, 154, 155, 157, 158, 151 | AIAD-196, 197, 198, 200, 226, 227 |
| backend B (auth, metrics, AI) | AIAD-104, 121, 122, 123, 124, 125, 131, 139, 140, 141, 142, 144, 145, 146, 147 | AIAD-159, 160, 161, 162, 163, 164, 165, 166, 167, 168, 169, 172, 175, 176, 178, 182, 189, 190 | AIAD-193, 194, 201, 204, 205, 207, 208, 209, 210, 211, 213 |
| frontend | AIAD-105, 126, 143, 148 | AIAD-279 (first), 156, 170, 171, 177, 179, 180, 181, 183, 184, 185 | AIAD-191, 192, 195, 199, 202, 203, 206, 212, 228, 229 |
| qa / docs | AIAD-107, 119, 120, 230 | AIAD-173, 186, 187 | AIAD-217, 218, 220, 221, 222, 223 |

## 5. Critical path

1. **Deploy path:** AIAD-104 → AIAD-108 → AIAD-110 → AIAD-111 (needs AIAD-100) → AIAD-112 (IT Ops) → AIAD-113 walking skeleton. A delay in AIAD-100 or AIAD-112 blocks M1.
2. **Data path:** AIAD-104 → AIAD-114 → AIAD-115 → AIAD-117 → AIAD-118 → AIAD-127 → AIAD-130 → AIAD-132 → AIAD-133 → AIAD-266 (MOCO scope, 2026-11-30; AIAD-141 is parked, §12) → AIAD-164 (`run_curated_sql`) → AIAD-168. The real backfill needs AIAD-102 (source accounts) and the worker wiring: AIAD-138 → AIAD-269 → AIAD-270 (§12).
3. **AI path:** AIAD-115 → AIAD-159 (checkpointer tables) → AIAD-161 → AIAD-162 → AIAD-172 → AIAD-173 → AIAD-174 (eval on deploy) → AIAD-213 (management set; needs AIAD-150).
4. **Release path:** AIAD-111 → AIAD-214 `deploy-prod.yml` (needs AIAD-216, Production on the shared VM) → AIAD-219 security review → Gate 4.

## 6. Must-include items from Gate 2

| Item | Where |
| --- | --- |
| Decision 10: `deploy/compose.yaml` and `deploy/.env.example` from architecture §12 (risk:high, Sprint 1) | AIAD-108 (+ CI check AIAD-109) |
| Decision 13: align `docs/ai-usage-policy.md` and `docs/prd.md` with ADR-005, 008, 009, 010, 011 (architecture §14 items 1–3, 10, 11, 12) | AIAD-107 |
| `deploy-dev.yml` and `promote-staging.yml` for `host: dedicated` (SSH forced command, ADR-011, risk:high) | AIAD-111 (deploy script AIAD-110) |
| Manual `deploy-prod.yml` with the actor guard (ADR-010, decisions 1–2, risk:high), before Gate 4 | AIAD-214 (Sprint 3) |
| Dev and Staging ready before Sprint 1 (IT Ops) | AIAD-100 (Sprint 0), AIAD-112 (fills `.env` once AIAD-108 is merged) |
| Decision 9: OpenAI readiness before the first real embedding run | AIAD-103 (Sprint 0; AIAD-145 depends on it) |
| OQ-31: agent credentials for PRs; no bot account, ADR-014 accepted 2026-11-11 (Tech Lead) | AIAD-99 |

## 7. PR #5 review findings

| # | Finding | Handled as | Key |
| --- | --- | --- | --- |
| 1 | Worker RLS policy uses `FOR ALL`; narrow it to the needed commands (ADR-003) | Acceptance criteria | AIAD-128 (job queue: per-command policies on `app.job`), AIAD-129 (outbox), AIAD-117 and AIAD-118 (core write policies), AIAD-120 (policy test fails on any `cmd = 'ALL'` worker policy) |
| 2 | Decode check on `returnTo` (percent-encoded `//`, `/\`, schemes; ADR-004) | Acceptance criteria | AIAD-122 |
| 3 | asyncpg multi-statement execution in `run_curated_sql` (ADR-006) | Acceptance criteria | AIAD-164 (extended protocol only; driver-level test with sqlglot bypassed) |
| 4 | Owner of the LangGraph checkpointer tables in `agent` (migrations vs library `setup()`) | Own task | AIAD-159 |
| 5 | Webhook replay protection (timestamp, signature, nonce/idempotency; ADR-007) | Acceptance criteria | AIAD-200 |
| 6 | Inactive-role settings (REQ-054): how they stay inactive and how they are tested | Own task | AIAD-151 (the CHECK constraint on `tenant_group_map.role` is set in AIAD-116) |

## 7a. PR #6 review follow-ups (AIAD-230)

Gate 3 accepted the 8 findings of the last PR #6 review (2026-11-11 08:35 UTC) as open. AIAD-230 handles them.

| # | Finding | Handled as | Key |
| --- | --- | --- | --- |
| 1 | Upload samples go to the AI provider; Done when misses masking, confirm/save and file deletion | risk:high; Done when checks for masking, confirm/save (REQ-047), dropped columns and file deletion | AIAD-197 |
| 2 | Data-access, export and widget-SQL APIs over per-person data are risk:medium | risk:high, as for AIAD-182 and AIAD-184 | AIAD-147, AIAD-193, AIAD-194 |
| 3 | Tech Lead answer to decision 8 in a pending pack | Skipped: Gate 3 is approved and the Tech Lead recorded decision 8 | — |
| 4 | Size exemption in the Tech Lead notes of a pending pack | Skipped: Gate 3 is approved and the Tech Lead recorded the exemption | — |
| 5 | AIAD-99 depends on ADR-014, which is not tracked | ADR-014 on its own branch and PR; the link from AIAD-99 is pending PR #8 | AIAD-99 |
| 6 | The model layer carries personal data to a non-EU provider | risk:high | AIAD-144 |
| 7 | Phase 3 spend is a lower bound | Labelled as a lower bound in `docs/metrics.md` | — |
| 8 | REQ-078 traced to 118 tasks through the "synthetic data only" constraint | Open: `scripts/trace.mjs` reads every REQ ID in a brief; a fix needs a script change (note on AIAD-230) | AIAD-230 |

## 8. External and blocked items

| Key | Owner | Due | Blocks |
| --- | --- | --- | --- |
| AIAD-99 | Tech Lead | Before any Production secret is added (Tech Lead 2026-12-15) | The Production secrets in AIAD-216, and so the first Production deploy |
| AIAD-100 | IT Operations | Before Sprint 1 | AIAD-111, AIAD-112 |
| AIAD-101 | IT Operations | Before Sprint 1 | AIAD-122 |
| AIAD-102 | Tech Lead (MOCO and Notion credentials); Jira optional, not used now | Before the first real sync on Dev | The first real MOCO and TeamOS sync (AIAD-137 backfill through the AIAD-270 worker wiring, AIAD-149); not the code of AIAD-132, AIAD-134, AIAD-136 (Tech Lead 2026-11-26) |
| AIAD-103 | Tech Lead | Before the first real embedding run (Sprint 1) | AIAD-145 |
| AIAD-112 | IT Operations | Early Sprint 1, after AIAD-108 and AIAD-110 merge | AIAD-113 |
| AIAD-149 | IT Operations | After the first Sprint 1 backfill | Production sizing (AIAD-216) |
| AIAD-150 | Management (COO) | End of Sprint 1 | AIAD-213; metric approval |
| AIAD-188 | Tech Lead | After Sprint 1 | AIAD-189, AIAD-190 (Could) |
| AIAD-216 | IT Operations | Before Gate 4 | AIAD-214 |
| AIAD-219 | IT Operations | Before Gate 4 | Gate 4 |
| AIAD-224 | Management (COO) | Before Gate 4 | Gate 4 |
| AIAD-225 | Tech Lead and IT Operations | Before each onboarding (no fixed date) | Real data of EW-Tec and futurebrains |

## 9. Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Sprint 1 is large (45 agent tasks, 37 of them risk:high) | Sprint 1 token cap (17M) and Tech Lead review load | Strict order (set-up → deploy → skeleton → foundation); AIAD-149 and HubSpot stay out of the critical path; move AIAD-139, AIAD-143 or AIAD-145 to Sprint 2 if the 80% pause triggers |
| Many risk:high PRs need Tech Lead approval | Review queue | Batch reviews daily; risk:high briefs list the threat in the PR template (AIAD-106). Closed on 2026-12-02 (AIAD-294): agents merge risk:high PRs after the merge checklist (ADR-014) |
| External items late (AIAD-100, AIAD-102, AIAD-112) | No Dev deploy, no real backfill | Synthetic fixtures and the local Compose stack let the code proceed; the Orchestrator tracks the items daily |
| Shared VM memory (architecture §14 item 7) | OOM during backfills | Low-lane backfill outside 08:00–18:00; AIAD-149 review |
| GitHub Free Actions minutes | Workflows stop | Caches and one image build per SHA (AIAD-106, AIAD-111) |
| LangGraph checkpointer schema drift | Broken sessions after an upgrade | Pinned version and drift test (AIAD-159) |
| Could items (webhooks, Claude, GitHub) | Scope pressure | Cut order: webhooks (AIAD-200) first, then AIAD-189/190, then AI widgets (AIAD-175–177); a cut needs a change request |

## 10. Assumptions (defaults chosen)

1. Decision 10 puts `deploy/compose.yaml` in Sprint 1, while decision 3 wants Dev and Staging ready before Sprint 1. The plan splits the IT Ops work: the host base (AIAD-100) comes before Sprint 1; filling `.env` and installing the deploy script (AIAD-112) follows in early Sprint 1, after AIAD-108 and AIAD-110 merge.
2. Decision 9 (Tech Lead answer): standard OpenAI API, no EU project. AIAD-103 therefore checks readiness of the project and key, not EU eligibility. **Changed by the Tech Lead on 2026-11-16:** OpenAI EU projects in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216); AIAD-144 checks the EU eligibility of the chosen models and endpoints (ADR-005 amendment).
3. Repository layout `backend/`, `frontend/`, `deploy/`, `eval/`, `perf/` (not fixed by the architecture; set by AIAD-104 and AIAD-105).
4. The database driver for `run_curated_sql` is open (the ADRs say psycopg, SQLAlchemy async often uses asyncpg). AIAD-164 accepts either if the driver-level multi-statement test passes.
5. OQ defaults from architecture §13 apply: OQ-05 (audit text for Management only, AIAD-204), OQ-14 (50% quota, quiet hours, AIAD-130/137), OQ-15 (sessions 12 months, live results not saved, AIAD-166/208), OQ-17 (429 at cap, AIAD-169), OQ-19 (Management sets thresholds and margin targets, AIAD-227), OQ-26 (MOCO live lookups through the API unless the MOCO MCP server works unattended, AIAD-167; live MOCO contact lookups allowed, Tech Lead 2026-11-30), OQ-33 (originals deleted after mapping or 7 days, AIAD-196/197), OQ-37 (8 h / 60 min, AIAD-123).
6. HubSpot (AIAD-153) is in Sprint 2 and uses synthetic fixtures; the real sync starts when access exists (OQ-04).
7. Tasks AIAD-104, AIAD-105 and AIAD-107 are `ready` (no dependency). All other tasks are `backlog` until their dependencies are done.
8. Alembic revision numbers in the briefs (`0001` to `0030`) are placeholders, because the dependencies do not force one merge order for all migration tasks. Each migration task sets `down_revision` to the current head on `development` at rebase and takes the next free number. A CI test from AIAD-114 fails when `alembic heads` shows more than one head (PR #6 review finding 5).

## 11. Task order per sprint

Order is the build order inside the sprint (equal to `rank`). Follow-up items that are not listed here are ordered by their `rank` in the backlog. "Lane" is the area tag; `external` marks non-agent items.

### Sprint 0: before Sprint 1 (external)

| # | Key | Task | Lane | Risk | Est | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | [AIAD-99](tasks/AIAD-99.md) | External: set up agent credentials for PRs (OQ-31, scope per ADR-014) | external | high | S | — |
| 2 | [AIAD-100](tasks/AIAD-100.md) | External: prepare Dev and Staging on the shared VM (folders, deploy users, keys, DNS, TLS, allow-list) | external | high | M | — |
| 3 | [AIAD-101](tasks/AIAD-101.md) | External: Entra app registration and Code Invention AIAD groups | external | high | S | — |
| 4 | [AIAD-102](tasks/AIAD-102.md) | External: read-only service accounts for MOCO, Jira and Notion (Code Invention); HubSpot when access exists | external | high | S | — |
| 5 | [AIAD-103](tasks/AIAD-103.md) | External: OpenAI API project and key ready before the first real embedding run (Gate 2 decision 9) | external | high | S | — |

### Sprint 1: foundation

| # | Key | Task | Lane | Risk | Est | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | [AIAD-104](tasks/AIAD-104.md) | Scaffold the Python backend package and GET /health | backend | high | M | — |
| 2 | [AIAD-105](tasks/AIAD-105.md) | Scaffold the React frontend with the app shell and English UI | frontend | high | M | — |
| 3 | [AIAD-106](tasks/AIAD-106.md) | Replace the CI placeholder with stack lint, tests, coverage gate, secret scan and audits | devops | high | M | AIAD-104, AIAD-105 |
| 4 | [AIAD-107](tasks/AIAD-107.md) | Align ai-usage-policy.md and prd.md with ADR-005, 008, 009, 010 and 011 (Gate 2 decision 13) | docs | low | S | — |
| 5 | [AIAD-108](tasks/AIAD-108.md) | Create deploy/compose.yaml and deploy/.env.example from architecture §12 (Gate 2 decision 10) | devops | high | M | AIAD-104, AIAD-105 |
| 6 | [AIAD-109](tasks/AIAD-109.md) | Add a CI check of deploy/compose.yaml for ports, limits, restart policy and networks | devops | high | S | AIAD-108, AIAD-106 |
| 7 | [AIAD-110](tasks/AIAD-110.md) | Write the forced-command deploy script for the VM | devops | high | M | AIAD-108 |
| 8 | [AIAD-111](tasks/AIAD-111.md) | Rewrite deploy-dev.yml and promote-staging.yml for host: dedicated (SSH forced command) | devops | high | M | AIAD-110, AIAD-100 |
| 9 | [AIAD-112](tasks/AIAD-112.md) | External: fill Dev and Staging .env from deploy/.env.example and install deploy.sh | external | high | S | AIAD-108, AIAD-110, AIAD-100 |
| 10 | [AIAD-113](tasks/AIAD-113.md) | Walking skeleton: browser → web → api → db on Dev, with nginx proxy rules and security headers | devops | high | M | AIAD-111, AIAD-112, AIAD-114 |
| 11 | [AIAD-114](tasks/AIAD-114.md) | Create database roles, schemas and the set_config revoke with Alembic | backend | high | M | AIAD-104 |
| 12 | [AIAD-115](tasks/AIAD-115.md) | Set tenant, user and roles per transaction in the API and the worker | backend | high | M | AIAD-114 |
| 13 | [AIAD-116](tasks/AIAD-116.md) | Create app.tenant, tenant_group_map, user_account and web_session with RLS and seed the four tenants | backend | high | M | AIAD-115 |
| 14 | [AIAD-117](tasks/AIAD-117.md) | Create core tables for clients, projects, people, teams, contracts, absences, time and finance with RLS | backend | high | M | AIAD-115 |
| 15 | [AIAD-118](tasks/AIAD-118.md) | Create raw.record and core tables for deals, issues, sprints, documents, chunks, datasets and links with RLS | backend | high | M | AIAD-117 |
| 16 | [AIAD-119](tasks/AIAD-119.md) | Build the synthetic data generator for tests and the eval tenant | qa | low | M | AIAD-118, AIAD-116 |
| 17 | [AIAD-120](tasks/AIAD-120.md) | Build the tenant isolation test suite (schema, isolation, pool, settings, grant and policy tests) | qa | high | M | AIAD-119, AIAD-118 |
| 18 | [AIAD-121](tasks/AIAD-121.md) | Add structured JSON logging with request IDs and a redaction filter | backend | medium | S | AIAD-104 |
| 19 | [AIAD-122](tasks/AIAD-122.md) | Implement Entra login and callback with PKCE, server session and a decoded returnTo check | backend | high | M | AIAD-116, AIAD-101 |
| 20 | [AIAD-123](tasks/AIAD-123.md) | Add logout, session idle and absolute expiry, and CSRF double-submit with Origin check | backend | high | M | AIAD-122 |
| 21 | [AIAD-124](tasks/AIAD-124.md) | Map Entra groups to tenant roles, add GET /api/me, tenant switch and the group-map CLI | backend | high | M | AIAD-122 |
| 22 | [AIAD-125](tasks/AIAD-125.md) | Add route role guards so Admin-only users get 403 on data APIs | backend | high | S | AIAD-124 |
| 23 | [AIAD-126](tasks/AIAD-126.md) | Add login redirect, no-access page, tenant switch and sign-out to the frontend | frontend | high | M | AIAD-124, AIAD-105 |
| 24 | [AIAD-127](tasks/AIAD-127.md) | Define the connector contract, the allowlisted raw writer and the sync tables | backend | high | M | AIAD-118 |
| 25 | [AIAD-128](tasks/AIAD-128.md) | Build the Postgres job queue with fair lanes, the worker loop and the APScheduler enqueuer | backend | high | M | AIAD-127 |
| 26 | [AIAD-129](tasks/AIAD-129.md) | Add the transactional outbox and the dispatcher | backend | high | S | AIAD-128 |
| 27 | [AIAD-130](tasks/AIAD-130.md) | Build the source HTTP client: GET only, rate budgets, 429 handling and a call recorder | backend | high | M | AIAD-127 |
| 28 | [AIAD-131](tasks/AIAD-131.md) | Store source credentials encrypted and add the Admin credential and test-connection API | backend | high | M | AIAD-130, AIAD-125 |
| 29 | [AIAD-132](tasks/AIAD-132.md) | Sync MOCO people, contracts, absences and time entries | backend | high | M | AIAD-130, AIAD-117, AIAD-102 |
| 30 | [AIAD-133](tasks/AIAD-133.md) | Sync MOCO clients, projects, tasks, budgets, invoices, planned billing and internal cost rates | backend | high | M | AIAD-132 |
| 31 | [AIAD-134](tasks/AIAD-134.md) | Sync Jira issues, sprints and status changes for selected projects, never TAL | backend | high | M | AIAD-130, AIAD-118, AIAD-102 |
| 32 | [AIAD-135](tasks/AIAD-135.md) | Add app.excluded_page and the Admin excluded-pages API with the initial list per tenant | backend | high | S | AIAD-125, AIAD-127 |
| 33 | [AIAD-136](tasks/AIAD-136.md) | Sync the TeamOS projects database and client page properties, skipping excluded pages | backend | high | M | AIAD-130, AIAD-118, AIAD-135, AIAD-102 |
| 34 | [AIAD-137](tasks/AIAD-137.md) | Run 24-month backfills on the low lane with checkpoint resume and the manual sync trigger | backend | medium | M | AIAD-128, AIAD-132 |
| 35 | [AIAD-138](tasks/AIAD-138.md) | Schedule hourly incremental syncs from the last successful cursor | backend | low | S | AIAD-137 |
| 36 | [AIAD-139](tasks/AIAD-139.md) | Match people across Entra ID, MOCO and Jira by email with manual overrides | backend | high | M | AIAD-132, AIAD-134, AIAD-124 |
| 37 | [AIAD-140](tasks/AIAD-140.md) | Create curated utilization, billable ratio and budget burn with agg_hours_daily | backend | high | M | AIAD-117, AIAD-129 |
| 38 | [AIAD-141](tasks/AIAD-141.md) | Create curated revenue, revenue forecast, project margin and unbilled hours (**parked**, MOCO scope 2026-11-30; §12) | backend | high | M | AIAD-140, AIAD-133, AIAD-265 |
| 39 | [AIAD-142](tasks/AIAD-142.md) | Add versioned metric definitions with Management approval and the draft label | backend | high | M | AIAD-140, AIAD-125 |
| 40 | [AIAD-143](tasks/AIAD-143.md) | Build the metrics screen with definition, version, status and approve action | frontend | low | S | AIAD-142, AIAD-126 |
| 41 | [AIAD-144](tasks/AIAD-144.md) | Build the provider-agnostic model layer for OpenAI and Azure OpenAI | backend | high | M | AIAD-104 |
| 42 | [AIAD-145](tasks/AIAD-145.md) | Index TeamOS pages: chunk, embed and tag, with update and delete on change | backend | high | M | AIAD-136, AIAD-144, AIAD-129, AIAD-103 |
| 43 | [AIAD-146](tasks/AIAD-146.md) | Define the versioned widget spec, its JSON Schema and the validate endpoint | backend | low | S | AIAD-104 |
| 44 | [AIAD-147](tasks/AIAD-147.md) | Compile widget queries to SQL on curated views with allowlists, batching and ETag | backend | high | M | AIAD-146, AIAD-140, AIAD-142 |
| 45 | [AIAD-230](tasks/AIAD-230.md) | Fix the open PR #6 review findings: risk labels, AIAD-197 checks, plan counts, spend note | docs | high | S | — |
| 46 | [AIAD-148](tasks/AIAD-148.md) | Build the WidgetRenderer for KPI, line, bar and table with accessible charts | frontend | low | M | AIAD-146, AIAD-105 |
| 47 | [AIAD-149](tasks/AIAD-149.md) | External: IT Operations memory review after the first Sprint 1 backfill (Gate 2 decision 1) | external | high | S | AIAD-137 |
| 48 | [AIAD-150](tasks/AIAD-150.md) | External: management delivers the question set and approves the metric definitions by the end of Sprint 1 | external | low | S | — |
| 49 | [AIAD-262](tasks/AIAD-262.md) | Drop app.excluded_page.title and tighten the excluded-pages request schema | backend | high | S | AIAD-135 |
| 50 | [AIAD-263](tasks/AIAD-263.md) | Show the approver name on the metrics screen from app.user_account | backend | high | S | AIAD-142, AIAD-143 |
| 51 | [AIAD-266](tasks/AIAD-266.md) | Restrict the MOCO sync to users, absences and time entries with a per-tenant area config (rank 1050: first open Sprint 1 task, §12) | backend | high | M | AIAD-132, AIAD-133 |
| 52 | [AIAD-267](tasks/AIAD-267.md) | Add the aiad moco-areas CLI to show and set the per-tenant MOCO area config | backend | high | S | AIAD-266 |
| 53 | [AIAD-268](tasks/AIAD-268.md) | Keep the MOCO user role on the person (OQ-45) | backend | high | S | AIAD-266 |
| 54 | [AIAD-269](tasks/AIAD-269.md) | Pass the high-water mark of the last successful sync run as since to the MOCO, Jira and TeamOS incremental syncs (rank 1352, §12) | backend | medium | M | AIAD-138, AIAD-266 |
| 55 | [AIAD-270](tasks/AIAD-270.md) | Wire the sync worker: register sync.backfill and sync.incremental with per-source connector factories (rank 1355, §12) | backend | high | M | AIAD-138, AIAD-269, AIAD-266, AIAD-137, AIAD-131, AIAD-136, AIAD-139 |

### Sprint 2: AI chat and dashboards

| # | Key | Task | Lane | Risk | Est | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | [AIAD-151](tasks/AIAD-151.md) | Add the inactive employee, team lead and client RLS policies and prove they stay inactive | backend | high | M | AIAD-140, AIAD-266, AIAD-120 |
| 2 | [AIAD-152](tasks/AIAD-152.md) | Create curated pipeline and delivery health with agg_issue_daily | backend | high | M | AIAD-140, AIAD-134 |
| 3 | [AIAD-153](tasks/AIAD-153.md) | Sync HubSpot companies, deals, owners and deal-company links | backend | high | M | AIAD-130, AIAD-118 |
| 4 | [AIAD-154](tasks/AIAD-154.md) | Reconcile deleted, deselected and excluded records nightly across raw, core, aggregates and index | backend | high | M | AIAD-138, AIAD-270, AIAD-145, AIAD-134, AIAD-136 |
| 5 | [AIAD-155](tasks/AIAD-155.md) | Add the connector config API with Jira project selection and sync filters | backend | medium | S | AIAD-131, AIAD-134 |
| 6 | [AIAD-279](tasks/AIAD-279.md) | Apply the Code Invention design tokens: theme module, fonts and token-based colours in existing components | frontend | low | M | — |
| 7 | [AIAD-156](tasks/AIAD-156.md) | Show sync status and data freshness: GET /api/freshness and the header indicator | frontend | low | M | AIAD-138, AIAD-126 |
| 8 | [AIAD-157](tasks/AIAD-157.md) | Suggest client and project links across sources and add confirm and reject APIs | backend | medium | M | AIAD-133, AIAD-134, AIAD-136, AIAD-144, AIAD-266 |
| 9 | [AIAD-158](tasks/AIAD-158.md) | Build hybrid knowledge search on v_knowledge_chunk with filters | backend | high | M | AIAD-145 |
| 10 | [AIAD-159](tasks/AIAD-159.md) | Own the LangGraph checkpointer tables in schema agent through Alembic, with RLS on the thread_id prefix | backend | high | M | AIAD-114, AIAD-115 |
| 11 | [AIAD-160](tasks/AIAD-160.md) | Create the append-only audit log and the agent audit callback | backend | high | M | AIAD-115, AIAD-144 |
| 12 | [AIAD-161](tasks/AIAD-161.md) | Build the LangGraph agent graph: guard, agent loop, answer, 30 s deadline | backend | medium | M | AIAD-159, AIAD-144, AIAD-160 |
| 13 | [AIAD-162](tasks/AIAD-162.md) | Add chat session endpoints and the SSE message stream | backend | high | M | AIAD-161, AIAD-125 |
| 14 | [AIAD-163](tasks/AIAD-163.md) | Add the get_metric agent tool with definition version and freshness | backend | medium | S | AIAD-161, AIAD-147 |
| 15 | [AIAD-164](tasks/AIAD-164.md) | Add run_curated_sql: sqlglot check, aiad_ai role, read-only, timeout, row cap, single statement | backend | high | M | AIAD-161, AIAD-140 |
| 16 | [AIAD-165](tasks/AIAD-165.md) | Add search_knowledge and resolve_entity tools with data blocks | backend | medium | M | AIAD-161, AIAD-158, AIAD-157 |
| 17 | [AIAD-166](tasks/AIAD-166.md) | Add live lookup tools for Jira and TeamOS and drop results from saved state | backend | high | M | AIAD-161, AIAD-134, AIAD-136 |
| 18 | [AIAD-167](tasks/AIAD-167.md) | Add live lookup tools for MOCO and HubSpot | backend | high | S | AIAD-166, AIAD-153, AIAD-133 |
| 19 | [AIAD-168](tasks/AIAD-168.md) | Harden the agent against prompt injection from source and upload content | backend | high | S | AIAD-165, AIAD-166 |
| 20 | [AIAD-169](tasks/AIAD-169.md) | Enforce monthly AI token and cost caps per tenant in the guard node and add the caps API | backend | high | M | AIAD-161, AIAD-160 |
| 21 | [AIAD-170](tasks/AIAD-170.md) | Build the chat panel with streamed answers, sessions and inline widgets | frontend | low | M | AIAD-279, AIAD-162, AIAD-148 |
| 22 | [AIAD-171](tasks/AIAD-171.md) | Show metric, definition version, freshness and queries under every answer | frontend | low | S | AIAD-170 |
| 23 | [AIAD-172](tasks/AIAD-172.md) | Build the evaluation harness: aiad eval CLI, grading and app.eval_run | backend | high | M | AIAD-162, AIAD-119 |
| 24 | [AIAD-173](tasks/AIAD-173.md) | Write the synthetic evaluation set of about 50 cases with 10 or more injection cases | qa | low | M | AIAD-172, AIAD-119 |
| 25 | [AIAD-174](tasks/AIAD-174.md) | Run the evaluation in the deploy script: 10-case smoke on Dev, full set on Staging | devops | high | S | AIAD-173, AIAD-110 |
| 26 | [AIAD-175](tasks/AIAD-175.md) | Add the propose_widget tool with interrupt and the proposal SSE event | backend | medium | M | AIAD-161, AIAD-146 |
| 27 | [AIAD-176](tasks/AIAD-176.md) | Add the approvals API that applies an AI widget only after a matching user approval | backend | high | M | AIAD-175, AIAD-178, AIAD-160 |
| 28 | [AIAD-177](tasks/AIAD-177.md) | Show AI widget previews in the chat with approve and reject | frontend | low | S | AIAD-176, AIAD-170 |
| 29 | [AIAD-178](tasks/AIAD-178.md) | Add dashboards and widgets CRUD with layout save, view-only sharing and copy | backend | high | M | AIAD-146, AIAD-125 |
| 30 | [AIAD-179](tasks/AIAD-179.md) | Build the dashboard grid with drag, resize and keyboard move and resize controls | frontend | low | M | AIAD-279, AIAD-178, AIAD-148 |
| 31 | [AIAD-180](tasks/AIAD-180.md) | Build the dashboard list, create, add-widget and share screens | frontend | low | M | AIAD-179 |
| 32 | [AIAD-181](tasks/AIAD-181.md) | Add global date range and client filters to every dashboard | frontend | low | S | AIAD-179, AIAD-147 |
| 33 | [AIAD-182](tasks/AIAD-182.md) | Add GET /api/clients and GET /api/clients/{id}/360 | backend | high | M | AIAD-152, AIAD-157, AIAD-158 |
| 34 | [AIAD-183](tasks/AIAD-183.md) | Build the Client 360 page | frontend | low | M | AIAD-279, AIAD-182, AIAD-148 |
| 35 | [AIAD-184](tasks/AIAD-184.md) | Ship the prebuilt Management Overview dashboard | frontend | high | M | AIAD-179, AIAD-181, AIAD-152 |
| 36 | [AIAD-185](tasks/AIAD-185.md) | Ship the prebuilt Capacity and Delivery dashboard | frontend | high | S | AIAD-184 |
| 37 | [AIAD-186](tasks/AIAD-186.md) | Add the never-store scan after a full synthetic sync and the PII inventory check | qa | medium | M | AIAD-133, AIAD-134, AIAD-136, AIAD-153, AIAD-145, AIAD-121, AIAD-266 |
| 38 | [AIAD-187](tasks/AIAD-187.md) | Run axe-core on every page and the E2E suite on Chromium and Firefox in CI | qa | high | M | AIAD-170, AIAD-179 |
| 39 | [AIAD-188](tasks/AIAD-188.md) | External: Tech Lead decides after Sprint 1 whether the Claude and GitHub connectors ship | external | low | S | — |
| 40 | [AIAD-189](tasks/AIAD-189.md) | Sync Claude usage and cost data through the connector contract (Could, if confirmed) | backend | high | M | AIAD-188, AIAD-130, AIAD-128 |
| 41 | [AIAD-190](tasks/AIAD-190.md) | Sync GitHub repositories, pull requests and commits through the connector contract (Could, if confirmed) | backend | high | M | AIAD-188, AIAD-130, AIAD-128 |

### Sprint 3: uploads, admin and release readiness

| # | Key | Task | Lane | Risk | Est | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | [AIAD-191](tasks/AIAD-191.md) | Build the client/project mapping screen and the people mapping screen | frontend | low | M | AIAD-157, AIAD-139 |
| 2 | [AIAD-192](tasks/AIAD-192.md) | Add sort, filter, group and paging to table widgets with TanStack Table | frontend | low | M | AIAD-148, AIAD-181 |
| 3 | [AIAD-193](tasks/AIAD-193.md) | Add server-side CSV export with formula escaping | backend | high | S | AIAD-147 |
| 4 | [AIAD-194](tasks/AIAD-194.md) | Add the drill-down API that returns the records behind a widget value | backend | high | S | AIAD-147 |
| 5 | [AIAD-195](tasks/AIAD-195.md) | Add the drill-down panel and client links to Client 360 | frontend | high | S | AIAD-194, AIAD-192 |
| 6 | [AIAD-196](tasks/AIAD-196.md) | Accept CSV and XLSX uploads up to 20 MB for Management users | backend | high | M | AIAD-125, AIAD-118 |
| 7 | [AIAD-197](tasks/AIAD-197.md) | Propose and confirm the column mapping of an upload with never-store warnings | backend | high | M | AIAD-196, AIAD-144 |
| 8 | [AIAD-198](tasks/AIAD-198.md) | Replace datasets on re-upload and use them in widgets and the query_dataset tool | backend | high | M | AIAD-197, AIAD-147, AIAD-161 |
| 9 | [AIAD-199](tasks/AIAD-199.md) | Build the upload and mapping confirmation screens and the dataset widget source | frontend | low | M | AIAD-197, AIAD-180 |
| 10 | [AIAD-200](tasks/AIAD-200.md) | Receive verified Jira and HubSpot webhooks with replay protection and fetch the current record (Could) | backend | high | M | AIAD-128, AIAD-134, AIAD-153 |
| 11 | [AIAD-201](tasks/AIAD-201.md) | Add the sync overview API with status, last run, duration, counts and errors per connector | backend | low | S | AIAD-138 |
| 12 | [AIAD-202](tasks/AIAD-202.md) | Build the Admin connectors screen: credentials, test, Jira projects, filters and sync overview | frontend | medium | M | AIAD-201, AIAD-155, AIAD-131 |
| 13 | [AIAD-203](tasks/AIAD-203.md) | Build the TeamOS excluded-pages screen | frontend | medium | S | AIAD-135, AIAD-126 |
| 14 | [AIAD-204](tasks/AIAD-204.md) | Add the audit log review API with OQ-05 content rules | backend | high | S | AIAD-160, AIAD-125 |
| 15 | [AIAD-205](tasks/AIAD-205.md) | Add the AI usage API per day and month with share of cap | backend | low | S | AIAD-160, AIAD-169 |
| 16 | [AIAD-206](tasks/AIAD-206.md) | Build the Admin audit log, AI usage and AI caps screens | frontend | high | M | AIAD-204, AIAD-205, AIAD-169 |
| 17 | [AIAD-207](tasks/AIAD-207.md) | Add the fair-share limiter for the provider tokens-per-minute budget | backend | medium | S | AIAD-169 |
| 18 | [AIAD-208](tasks/AIAD-208.md) | Add daily retention jobs for the audit log and chat sessions (12 months) | backend | high | S | AIAD-160, AIAD-162 |
| 19 | [AIAD-209](tasks/AIAD-209.md) | Email IT Operations on failed sync runs, at most once per connector per hour | backend | high | S | AIAD-138 |
| 20 | [AIAD-210](tasks/AIAD-210.md) | Add the weekly freshness report from app.sync_run | backend | low | S | AIAD-138, AIAD-154 |
| 21 | [AIAD-211](tasks/AIAD-211.md) | Add the tenant onboarding checklist that blocks real connections until complete | backend | high | M | AIAD-131, AIAD-135, AIAD-169, AIAD-120 |
| 22 | [AIAD-212](tasks/AIAD-212.md) | Build the onboarding checklist screen | frontend | medium | S | AIAD-211 |
| 23 | [AIAD-213](tasks/AIAD-213.md) | Load and run the management evaluation set per onboarded tenant on Staging | backend | high | S | AIAD-172, AIAD-174, AIAD-150 |
| 24 | [AIAD-214](tasks/AIAD-214.md) | Write the manual deploy-prod.yml with the actor guard (ADR-010, Gate 2 decisions 1 and 2) | devops | high | M | AIAD-111, AIAD-216 |
| 25 | [AIAD-215](tasks/AIAD-215.md) | Write the encrypted nightly backup script and the restore procedure | devops | high | M | AIAD-108 |
| 26 | [AIAD-216](tasks/AIAD-216.md) | External: set up Production on the shared VM before Gate 4 (deploy user, key, memory reservation, backups, alerts) | external | high | M | — |
| 27 | [AIAD-217](tasks/AIAD-217.md) | Write the Locust load test and Playwright timing for dashboards, chat and fair share | qa | medium | M | AIAD-184, AIAD-185, AIAD-183, AIAD-162, AIAD-119, AIAD-207 |
| 28 | [AIAD-218](tasks/AIAD-218.md) | Add browser token and CSRF E2E tests and prepare the endpoint security review pack | qa | medium | M | AIAD-123, AIAD-113 |
| 29 | [AIAD-219](tasks/AIAD-219.md) | External: IT Operations endpoint security review before Gate 4 (OQ-38) | external | high | S | AIAD-218, AIAD-216 |
| 30 | [AIAD-220](tasks/AIAD-220.md) | Run the manual keyboard and 200% zoom check on every page before Gate 4 | qa | low | S | AIAD-187, AIAD-199, AIAD-206 |
| 31 | [AIAD-221](tasks/AIAD-221.md) | Write the technical documentation: architecture update, data model, connectors and index | docs | low | M | AIAD-154, AIAD-158 |
| 32 | [AIAD-222](tasks/AIAD-222.md) | Write the operations runbook: deploy, rollback, backup and restore, alerts, onboarding | docs | low | M | AIAD-215, AIAD-209, AIAD-211 |
| 33 | [AIAD-223](tasks/AIAD-223.md) | Write the user guide for Management users and Admins | docs | low | S | AIAD-199, AIAD-177, AIAD-206 |
| 34 | [AIAD-224](tasks/AIAD-224.md) | External: Code Invention UAT and written sign-off by the COO | external | low | S | AIAD-223, AIAD-222, AIAD-221 |
| 35 | [AIAD-225](tasks/AIAD-225.md) | External: EW-Tec and futurebrains onboarding prerequisites (contact, sources, Entra groups, excluded pages) | external | high | S | AIAD-211 |
| 36 | [AIAD-226](tasks/AIAD-226.md) | Index Jira issue summaries and descriptions for selected projects, never TAL (Could) | backend | high | S | AIAD-145, AIAD-134 |
| 37 | [AIAD-227](tasks/AIAD-227.md) | Flag projects at risk: v_project_risk and the thresholds API (Jira rules) | backend | high | M | AIAD-152 |
| 38 | [AIAD-228](tasks/AIAD-228.md) | Show at-risk flags with rule texts and the thresholds settings screen | frontend | low | S | AIAD-227, AIAD-184, AIAD-183 |
| 39 | [AIAD-229](tasks/AIAD-229.md) | Show comparison period change and target gap on KPI widgets | frontend | low | S | AIAD-148, AIAD-147, AIAD-180 |

## 12. Re-plan: MOCO scope (Management, 2026-11-30)

**Decision (Management, input through the Tech Lead, 2026-11-30):** the MOCO sync reads only users (names, teams, roles), absences and time entries. Time entries keep the project and task ID and name and the billable flag only. The code of the other MOCO areas stays and a per-tenant area config switches it off (REQ-003 amended, REQ-086 new). Utilization, budget burn, revenue, revenue forecast, project margin and unbilled hours wait until the scope widens. Requirements: `docs/requirements.md` ("Deferred: MOCO scope (Management, 2026-11-30)"). Open questions: OQ-45 to OQ-50.

**Order:** the read-only MOCO API key is ready. The Tech Lead enters it only after AIAD-266 is merged. AIAD-266 is therefore the first open Sprint 1 task (rank 1050, `ready`), ahead of AIAD-263, AIAD-145, AIAD-147 and AIAD-252.

### New items

| Key | Type | Title | Risk | Sprint | Rank | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| AIAD-264 | story | REQ-086 Configure the MOCO areas to sync per tenant | — | — | — | — |
| AIAD-265 | story | Widen the MOCO sync scope (placeholder until Management widens it) | — | — | — | — |
| AIAD-266 | task | Restrict the MOCO sync to users, absences and time entries with a per-tenant area config | high | 1 | 1050 | AIAD-132, AIAD-133 |
| AIAD-267 | task | Add the aiad moco-areas CLI to show and set the per-tenant MOCO area config | high | 1 | 1060 | AIAD-266 |
| AIAD-268 | task | Keep the MOCO user role on the person (OQ-45) | high | 1 | 1070 | AIAD-266 |
| AIAD-269 | task | Pass the high-water mark of the last successful sync run as since to the MOCO, Jira and TeamOS incremental syncs | medium | 1 | 1352 | AIAD-138, AIAD-266 |
| AIAD-270 | task | Wire the sync worker: register sync.backfill and sync.incremental with per-source connector factories | high | 1 | 1355 | AIAD-138, AIAD-269, AIAD-266, AIAD-137, AIAD-131, AIAD-136, AIAD-139 |

AIAD-266 is risk:high: it changes which personal data AIAD reads and stores, and it adds production sync config. Switching a MOCO area off stops the fetch and deletes nothing. The reconciliation does not touch earlier records of an off area (OQ-47b, Tech Lead 2026-11-30). There is no purge task.

AIAD-269 and AIAD-270 come from AIAD-138 decision 2, option (b) (Tech Lead 2026-11-30). AIAD-269 (risk:medium: it changes the change window, with no new field and no migration) replaces the fixed incremental windows (MOCO 35 days, Jira 2 h, TeamOS 2 days) with the start of the last successful run minus 10 minutes. So a run after failures covers the gap (REQ-075). AIAD-270 (risk:high: real syncs of personal data with stored credentials) is the worker wiring. It registers `sync.backfill` and `sync.incremental` in the worker registry with per-source connector factories, and it collects the wiring notes from the AIAD-133, AIAD-136, AIAD-137, AIAD-138 and AIAD-139 reviews. AIAD-269 blocks AIAD-270, so the first real sync never runs with the fixed windows. AIAD-154 now depends on AIAD-270 (the reconcile handler uses its factory). The key AIAD-269 was first used on this branch for a purge task that never reached `development`. That task is deleted, and the key now names the `since` task.

### Tech Lead decisions (2026-11-30)

| Question | Decision | Effect on the plan |
| --- | --- | --- |
| OQ-45 | Proposed default confirmed: keep the MOCO user ID, email, active flag and role. | AIAD-266, AIAD-268 briefs: "decided". |
| OQ-46 | Yes: the mapping screen may use the project ID and name from time entries. | AIAD-157, AIAD-182, AIAD-191, AIAD-266 briefs: "decided". |
| OQ-47a | Proposed default confirmed: no Admin screen or API for the area config; the `aiad_owner` CLI (AIAD-267) changes it. | AIAD-155, AIAD-202, AIAD-266, AIAD-267 briefs: "decided". |
| OQ-47b | Do not delete off-area data. Off stops the fetch and deletes nothing; the project needs all MOCO data later. | Purge task deleted (its key AIAD-269 now names the `since` task); AIAD-154, AIAD-186, AIAD-264, AIAD-265, AIAD-266, AIAD-267 updated. |
| OQ-48 | Confirmed: questions on on-hold data answer "no data yet". | AIAD-150, AIAD-173, AIAD-213 briefs: "decided". |
| AIAD-167 (OQ-50) | Live MOCO contact lookups are allowed (not a sync, nothing stored). Use the MOCO MCP server if OQ-26 supports it, otherwise the read-only API. | AIAD-167 brief and item widened. |
| AIAD-138 decision 2 | Option (b): a follow-up task passes the `since` high-water mark. | New AIAD-269 (`since`) and AIAD-270 (worker wiring). |

### Parked

| Key | Why | How it stays parked |
| --- | --- | --- |
| AIAD-141 | Needs invoices, planned billing and internal cost rates; revenue, forecast, margin and unbilled hours are deferred (REQ-019). Draft PR #117 keeps the branch. | `backlog`, dependency on the placeholder story AIAD-265. `promote` moves only tasks and only when every dependency is `done`; AIAD-265 stays `backlog` until the scope widens. Since 2026-12-09 the task has no sprint label (the Tech Lead closed sprint 2 without it); the planner gives it a sprint when the scope widens. |

### Narrowed (brief has a "Scope note (MOCO scope, Management 2026-11-30)")

| Key | Change |
| --- | --- |
| AIAD-147 | Query allowlist holds only metrics in scope; a deferred metric gives 422. |
| AIAD-151 | Dependency on the parked AIAD-141 replaced by AIAD-140 and AIAD-266; the `client_id` policy covers invoice tables only when they exist. |
| AIAD-164 | Dependency on the parked AIAD-141 replaced by AIAD-140; tests use the curated views that exist. |
| AIAD-150 | COO approves billable ratio, pipeline and delivery health; six deferred metrics stay draft; OQ-48 for questions. |
| AIAD-157 | MOCO side = project rows (ID and name) from time entries; no MOCO clients; depends on AIAD-266. |
| AIAD-167 | `live_lookup_moco` = time entry descriptions and contact details, live only, nothing stored (Tech Lead 2026-11-30); MCP if OQ-26 supports it, otherwise the API. |
| AIAD-173 | Metric cases on metrics in scope; at least two deferred-metric cases expect "no data yet" (OQ-48). |
| AIAD-182 | Client 360 API without revenue, forecast, margin and budget burn; dependency on AIAD-141 removed. |
| AIAD-184 | Management Overview with hours, billable ratio, pipeline and delivery health; dependency on AIAD-141 removed. |
| AIAD-185 | Capacity and Delivery without utilization. |
| AIAD-186 | Never-store scan on a fresh synthetic sync also checks that no record of an off MOCO area exists; earlier records of an area switched off later stay by design (OQ-47b); depends on AIAD-266. |
| AIAD-191 | MOCO appears on the mapping screen only as time-entry project rows. |
| AIAD-194 | Drill-down without invoices; dependency on AIAD-141 removed. |
| AIAD-227 | Jira rules only; no margin targets; dependency on AIAD-141 removed; title changed. |
| AIAD-228 | Thresholds screen without margin targets. |
| AIAD-154, AIAD-155, AIAD-202, AIAD-213 | Scope note only: reconcile skips off areas and keeps their earlier records (OQ-47b); no Admin API or screen for the area config; deferred-metric eval questions (OQ-48). |

AIAD-138 (in progress on its own branch) has no state change. Its comments name AIAD-269 and AIAD-270. The MOCO factory with `load_areas()` is part of AIAD-270.

### Risks of the re-plan

| Risk | Effect | Mitigation |
| --- | --- | --- |
| AIAD-266 grows over 400 lines (connector, mapping stubs, config, tests) | Longer review before the key can be entered | The brief names the split point: the mapping stub rows go to a second PR. |
| A factory without the area config | MOCO areas that are off are read | Safe default in the `MocoConnector` constructor (users, absences, time entries); AIAD-270 depends on AIAD-266 and calls `load_areas()`. |
| AIAD-270 grows over 400 lines (three factories, registry, MOCO mapping hook, `people.match` trigger) | Longer review before the first real sync | The brief names the split point: the MOCO mapping hook and the `people.match` trigger go to a second PR. |
| Curated views of AIAD-140 for utilization and budget burn stay in the database | A deferred metric could show an empty or wrong number | AIAD-147 keeps them out of the query allowlist; AIAD-150 keeps their definitions draft. |
| Jira and TeamOS records have no `raw` → `core` mapping step in the worker (only MOCO has `map_moco`) | Jira and TeamOS data stops in `raw` | Out of scope of AIAD-270; the Orchestrator checks whether a task covers it and asks the planner for one if not. |

## 13. Re-plan: UI from the design boards and real data on Dev (Tech Lead, 2026-12-04)

**Trigger.** The Tech Lead (2026-12-04): Sprint 2 shipped the features, but the pages look like wireframes and show little data. Decision: create the tasks now, in Sprint 2 (`sprint-2`), ranked ahead of the remaining Sprint 2 feature tasks. Gap analysis: `docs/design/ui-gap-analysis.md`.

**Scope.** No new requirement. The tasks build the existing pages to the Code Invention boards and make the approved syncs (REQ-003 with the MOCO scope of 2026-11-30, REQ-005, REQ-021) run on Dev. Desktop only (ADR-015). Requirement IDs of the new tasks: REQ-003, REQ-005, REQ-007, REQ-013, REQ-019, REQ-020, REQ-021, REQ-024, REQ-026, REQ-027, REQ-029, REQ-030, REQ-033, REQ-034, REQ-035, REQ-036, REQ-057, REQ-058, REQ-069, REQ-071, REQ-076, REQ-078, REQ-083, REQ-086; each brief names its own.

### New items

| Key | Lane | Risk | Est | Scope | Depends on |
| --- | --- | --- | --- | --- | --- |
| AIAD-313 | frontend | medium | M | App shell: 256 px sidebar (product mark, tenant switch, nav with icons), 56 px top bar (breadcrumbs, freshness, account menu), page container, `PageHeader`; adds `lucide-react` | none |
| AIAD-314 | frontend | low | M | Shared components: Button variants, Card, StatCard, Badge, Tabs, SegmentedControl, EmptyState, ErrorState, Skeleton, Alert | none |
| AIAD-315 | backend, devops | high | M | `aiad data-status` (counts only) and a `data` + `worker` block in the deploy summary | none |
| AIAD-316 | backend | high | M | TeamOS: client from the "Client" property of the project rows; `clientsDatabaseId` optional | none |
| AIAD-317 | frontend | low | S | Dashboards list: header, tabs, cards, create dialog | 313, 314 |
| AIAD-318 | frontend | low | M | Client 360: header with source badges, stat row, section cards | 313, 314 |
| AIAD-319 | frontend | low | M | Metrics: catalog table, status badges, detail card | 313, 314 |
| AIAD-320 | frontend | low | M | Chat: conversation sidebar, bubbles, AI label, steps, composer | 313, 314 |
| AIAD-321 | frontend | low | S | Clients list page and "Clients" nav item (the entry to Client 360) | 313, 314, 318 |
| AIAD-322 | frontend | low | M | Dashboard detail: header, filter toolbar, widget frames, "Arrange" mode, dialog | 313, 314, 317 |
| AIAD-323 | frontend | low | M | Widgets: KPI stat card, quiet charts, DS table, widget states | 313, 314 |
| AIAD-324 | frontend | medium | M | Chat answers as safe Markdown, sources as numbered chips; adds `react-markdown`, `remark-gfm` | 320 |
| AIAD-325 | frontend, backend | low | S | Management Overview in the template A layout: row 1 three KPIs, then the per-team and per-person bar charts, then Delivery health (hidden when Jira is not enabled); Deals hidden when HubSpot is not enabled; page header | 322, 323 |
| AIAD-326 | frontend | low | S | Home landing page: start cards, freshness, recent dashboards and conversations | 313, 314 |
| AIAD-327 | devops, external | high | S | Tech Lead on Dev: enable MOCO and TeamOS, first backfills, confirm links, seed dashboards, check real data | 315, 316 |

Ranks 2101 to 2133 put them ahead of every open Sprint 2 feature task (the lowest open feature rank is AIAD-174, 2240). AIAD-313 to AIAD-316 are `ready`; the others move to `ready` with `promote` when their dependencies are `done`.

### Batches (at most 4 tasks in flight; no two tasks of a batch touch the same file)

| Batch | Tasks | Shared-file rule |
| --- | --- | --- |
| 1 | AIAD-313, AIAD-314, AIAD-315, AIAD-316 | Only AIAD-313 changes `frontend/package.json`, `src/strings.ts` and `__root.tsx`. AIAD-314 only adds `components/ui/*` (and `button.tsx`). AIAD-315 and AIAD-316 both change `docs/runbook.md`: AIAD-315 owns it in this batch; AIAD-316 commits its runbook change last, after AIAD-315 has merged and `origin/development` is merged into its branch. |
| 2 | AIAD-317, AIAD-318, AIAD-319, AIAD-320 (AIAD-326 when a slot is free) | Each task stays in its own feature folder. None edits `src/strings.ts`: new strings go to the feature `strings.ts`. |
| 3 | AIAD-321, AIAD-322, AIAD-323, AIAD-324 | AIAD-322 is the only task that edits `src/strings.ts`. AIAD-323 owns `src/widgets/*` and `lib/theme.ts`. AIAD-324 owns `package.json` in this batch. |
| 4 | AIAD-325, AIAD-326 (if not done), then the feature tasks below | |
| external | AIAD-327 after AIAD-315 and AIAD-316 are on Dev (step 7 after AIAD-325) | |

### Changed dependencies of open Sprint 2 tasks (moved from `ready` to `backlog`)

| Task | New dependencies | Reason (file overlap) |
| --- | --- | --- |
| AIAD-300 | AIAD-322 | `FilterBar.tsx` |
| AIAD-305 | AIAD-318, AIAD-321 | `Client360View.tsx`, `features/client360/api.ts` |
| AIAD-299 | AIAD-320, AIAD-324 | `chat.test.tsx`, chat components |
| AIAD-177 | AIAD-320, AIAD-324 | chat message and sources components |
| AIAD-185 | AIAD-313, AIAD-325 | the new shell and the overview layout to copy |
| AIAD-187 | AIAD-319, AIAD-321, AIAD-324, AIAD-325, AIAD-326 | the axe check runs on the final pages |

The backend and devops tasks AIAD-174, AIAD-303, AIAD-309 and AIAD-312 have no file overlap and keep their order.

### Critical path

UI: AIAD-313 + AIAD-314 → AIAD-317 → AIAD-322 (with AIAD-323) → AIAD-325 → AIAD-185 and AIAD-187.
Data: AIAD-315 + AIAD-316 → Dev deploy → AIAD-327 (Tech Lead). The first backfill runs in the next quiet hours, so real data shows at the earliest on the day after both tasks merge.

### Definition of done for the UI tasks

Every UI brief names its board frame and its design-system components. A UI task is done when the PR has Playwright screenshots at 1280×800 and 1536×900 (mocked synthetic data) next to the board frame, with a table of the frame elements ("matches" or "differs: reason"), and no waiver; axe finds 0 serious or critical violations; the existing E2E specs are green; the design-token guard test of AIAD-279 passes. AIAD-314 has no page yet, so its PR has a table of components and design-system READMEs instead of screenshots.

### Tech Lead answers (2026-12-04)

1. **Board screenshots.** The Tech Lead took one screenshot per board: `docs/design/boards/` (`04-spacing-grid-layout.png`, `05-components.png` with the readable parts `05-components-1.png` to `05-components-3.png`, `06-interaction-states.png`, `07-navigation.png`, `08-dashboard-templates-a-e.png`, `09-ai-application-b.png`, `10-admin-documents-c-d.png`). UI PRs compare their Playwright screenshots with these files and with the values in the board source. Each open UI brief names its files. Board 11 (Responsive) has no screenshot: it is out of scope (ADR-015).
2. **Reflow.** The screenshots check 1280 px and 1536 px only (ADR-015). No 200% screenshot.
3. **No Jira for Code Invention.** There is no Jira token, and there will be none. When the Jira connector is not enabled for the tenant, the UI hides the Jira-based widgets and sections (Delivery health); it does not show "No data yet". AIAD-318 (Client 360), AIAD-325 (Overview) and AIAD-185 (Capacity and Delivery) have the rule. AIAD-325 keeps Delivery health as the full-width last row, so the Overview has three KPIs. AIAD-327 step 8 (Jira credential) is removed. HubSpot (Deals) now has the same rule: see answer 6.
4. **Synthetic demo tenant.** No demo tenant and no task for it.
5. **Home KPIs.** Confirmed as planned in AIAD-326 (no KPI numbers on Home).

Added later on 2026-12-04 (Tech Lead decision 2026-12-04, relayed by the Orchestrator):

6. **HubSpot hide rule.** HubSpot uses the same hide rule as Jira. The UI hides the Deals widgets and parts unless `GET /api/freshness` lists a `hubspot` connector, and also while that call loads or fails. It does not show "No data yet" for them. The Jira parts of Client 360 have the same rule (answer 3; already in the AIAD-318 brief). Open briefs with the rule and an acceptance check: AIAD-318 (Client 360: HubSpot badge, open deals stat card, deals table card), AIAD-325 (Overview: the "Deals, all stages" KPI), AIAD-327 (the step 9 check does not expect Deals). AIAD-182 and AIAD-186 are done and stay as they are. AIAD-305 shows no Deals widget (its HubSpot links already have `url: null`), and AIAD-194 is an API without a page part: no change.
7. **Client 360 "at risk" thresholds.** The fixed REQ-032 Jira thresholds (more than 20% of issues overdue, or sprint completion below 70%) in the Client 360 delivery health stat card are accepted now (AIAD-318). They become configurable with AIAD-44: AIAD-227 (thresholds API) and AIAD-228 (the frontend reads the thresholds from the API) replace the fixed values.
8. **Management Overview.** Confirmed: three KPIs, then the full-width Delivery health table as the last row, hidden when Jira is not enabled (AIAD-325). With HubSpot not enabled, the Deals KPI is hidden too (answer 6), and the KPI row keeps Hours and Billable ratio at width 4 each.

AIAD-313 stays risk:medium.

### Follow-ups (Tech Lead decisions 2026-12-04, relayed by the Orchestrator)

| Key | Rank | Lane | Risk | Est | Scope | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| AIAD-335 | 2125 | frontend, backend | low | M | Each widget in the dashboard API names its sources; `DashboardView` hides Jira and HubSpot widgets unless `/api/freshness` lists the source (gap from PR #228) | none |
| AIAD-336 | 2126 | frontend | medium | S | No Markdown images in chat answers; `[REQ-049]` test tag restored (PR #230) | none |
| AIAD-337 | 2127 | frontend | low | S | Flaky `grid.spec.ts:81`: drags at the grid snap threshold; fix at the root cause, no retry | none |
| AIAD-338 | 2128 | frontend | low | M | Widget skeleton, error with Retry and not-connected states on the dashboard page; stray `aiad-318-*.png` removed (PRs #229, #228) | none |

AIAD-325 now depends on AIAD-335 (the hide rule lives in `DashboardView`) and is back in `backlog`. AIAD-335 and AIAD-338 share `routes/dashboards/$id.tsx` and its route test: not in one batch. Only AIAD-337 edits `grid.spec.ts`. Decided for the resume tasks: the lock wait is `AI_ANSWER_TIMEOUT_SECONDS + 15` s (AIAD-309); a user without the Management role ends the job `done` with no retry (AIAD-309); the REQ-081 fair-share gap is recorded in the architecture, with no limiter task (AIAD-312).

### Risks of the re-plan

| Risk | Effect | Mitigation |
| --- | --- | --- |
| UI tasks touch shared files (`strings.ts`, `package.json`, `__root.tsx`) | Merge conflicts between parallel PRs | Batches above; feature-local `strings.ts`; one owner of `package.json` per batch. |
| A restyle breaks E2E selectors | Red CI on unrelated PRs | Each brief keeps the accessible names and routes, and updates only the selectors it changes. |
| 14 more agent tasks in Sprint 2 | The 60M sprint token cap | Most UI tasks are S or M and presentational; the Orchestrator checks spend at 80%. |
| The real TeamOS property names differ from the defaults | Client 360 still has no clients after the backfill | AIAD-316 adds the `clientProperty` config key; AIAD-315 shows the counts; a fix task follows. |
| GitHub Actions minutes block (seen 2026-12-03) | No Dev deploy and no deploy summary | The Orchestrator checks the Actions billing state before batch 1. |

### Added 2026-12-04: person name lookup in the chat (AIAD-332)

The Tech Lead (2026-12-04) asked for a task after a Dev chat question "hours for <name>" failed: the person filter of `get_metric` takes only a person ID, and `resolve_entity` maps only client and project names. AIAD-332 (backend, risk:high, M, rank 2134, `ready`, no dependencies) adds a `person` kind to `resolve_entity` through `curated.v_entity_name` (RLS on `core.person`: Management of the own tenant only; name and ID only, no email or role). It traces to REQ-038, which gets a fourth criterion for person names (no new requirement). It runs after the UI batches of this section and before the open Sprint 2 feature tasks. It touches no frontend file, so it can run in a free slot next to a UI batch; if another open task changes `eval/cases/*.yaml` or `docs/architecture.md`, the later PR merges `origin/development` before review.

## 14. Re-plan: Data sources page (Tech Lead, 2026-12-07)

The Tech Lead decided on 2026-12-07 that a non-technical Admin sets up the connectors in the app, never in the browser console and never through IT Operations. The product-analyst added REQ-087 to REQ-097 (epic AIAD-363, stories AIAD-355 to AIAD-362 and AIAD-364 to AIAD-366). The solution-architect added the design in `docs/architecture.md` §5.2. The Tech Lead answered OQ-51 to OQ-57 with option (a). **No build task of this plan starts before the Tech Lead approves the planning PR.**

### Goal of the rest of sprint 2
An Admin connects MOCO, TeamOS, Jira and HubSpot with an API key on the Data sources page, chooses what to sync, starts the first import, and creates the clients from the import, without the console and without IT Operations. This also replaces the console steps of AIAD-327 on Dev.

### Task order (sprint 2; the open sprint-2 work at ranks 300 to 312 comes first)

| Rank | Key | Title | Risk | Est. | Depends on | ≈ lines | ≈ tokens | Cumulative |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 311.5 | AIAD-367 | Record connector changes in the audit log with a new step type admin_change | risk:high | S | none | 180 | 0.6M | 62.2M |
| 313 | AIAD-349 | Validate the TeamOS connector config (Notion ID; page in place of a database) | risk:medium | S | none | 120 | 0.5M | 62.7M |
| 315 | AIAD-368 | Test each entity type of a source and explain the result in plain language (failure classes, one message list, 20 s limit) | risk:medium | M | AIAD-349 | 380 | 1M | 63.7M |
| 316 | AIAD-201 | Add the Data sources overview API: status, last successful sync, record counts, first-import state and run history | risk:high | M | AIAD-138, AIAD-368 | 380 | 1.3M | 65.0M |
| 317 | AIAD-369 | Add the dialog, stepper and toast components from design board 05 | risk:low | M | none | 300 | 0.9M | 65.9M |
| 318 | AIAD-370 | Add the connect API: test the unsaved access and save it only after a pass | risk:high | M | AIAD-367, AIAD-368 | 320 | 1.3M | 67.2M |
| 319 | AIAD-202 | Build the Data sources page: Admin sidebar entry, route and one card per source | risk:medium | M | AIAD-201 | 380 | 1.3M | 68.5M |
| 320 | AIAD-371 | List the Notion databases of the TeamOS access and resolve a pasted Notion link | risk:medium | M | AIAD-349, AIAD-368 | 340 | 1M | 69.5M |
| 321 | AIAD-372 | Start the first import after business hours or now (OQ-51 a), with audit | risk:medium | S | AIAD-367 | 160 | 0.6M | 70.1M |
| 322 | AIAD-373 | Build the connect dialog: access and test steps for the API key path | risk:medium | M | AIAD-369, AIAD-370, AIAD-202 | 390 | 1.3M | 71.4M |
| 323 | AIAD-374 | Add the "Choose what to sync" and "First import" steps to the connect dialog | risk:medium | M | AIAD-373, AIAD-371, AIAD-372 | 390 | 1.3M | 72.7M |
| 324 | AIAD-348 | Fix the Clients empty state: clients come from an Admin | risk:low | XS | none | 40 | 0.3M | 73.0M |
| 325 | AIAD-375 | Add the Review clients API: look-alike groups and create clients from a source | risk:high | M | none | 350 | 1.3M | 74.3M |
| 326 | AIAD-376 | Show the import result line and the Review clients page on the Data sources page | risk:medium | M | AIAD-375, AIAD-202, AIAD-348 | 380 | 1.3M | 75.6M |
| 327 | AIAD-379 | Amend ADR-009 for OAuth: token storage, refresh, state and the data flow (solution-architect) | risk:high | S | none | 150 | 0.5M | 76.1M |
| 328 | AIAD-380 | External: register the Notion public integration with one redirect URI per environment (Tech Lead and IT Operations) | risk:high | S | AIAD-379 | — | 0 | 76.1M |
| 329 | AIAD-377 | Create the standard dashboards automatically after the first successful import | risk:high | M | none | 380 | 1.3M | 77.4M |
| 330 | AIAD-378 | Show the standard dashboards state with "Try again" on the Data sources page | risk:low | S | AIAD-377, AIAD-202 | 120 | 0.5M | 77.9M |
| 331 | AIAD-191 | Build the client mapping screen: link suggestions, confirm and reject, and the registry client actions | risk:low | M | AIAD-157, AIAD-139, AIAD-291 | 380 | 1.3M | 79.2M |

**Added 2026-12-08 (sprint-2 planning follow-ups, see the last section; Tech Lead 2026-12-08):** AIAD-403 (rank 316.5, ≈0.5M), AIAD-402 (rank 332, ≈1.3M) and AIAD-406 (rank 333, ≈1.3M), the parts 2 of AIAD-191, and AIAD-404 (rank 2905.7, ≈1.3M) and AIAD-405 (rank 2905.8, ≈0.6M). The sprint-2 rows then end at ≈85.5M, still under the 106M cut line.

**Added 2026-12-08 (Tech Lead: full TeamOS project details on Client 360 in sprint 2; see "Client 360 TeamOS projects"):** AIAD-408 (rank 2905.81, ≈1.3M, new layout task), AIAD-397 (rank 2905.82, ≈1.3M), AIAD-398 (rank 2905.83, ≈1.3M) and AIAD-399 (rank 2905.84, ≈1.3M), moved from sprint 3. They come after every other sprint-2 row and run one at a time. Also the bug AIAD-407 (rank 320.5, ≈0.5M; Tech Lead 2026-12-08, main session). The sprint-2 rows then end at ≈91.2M (≈85.5M + 4 × 1.3M + 0.5M), still under the 106M cut line.

**Added 2026-12-08 (review follow-ups of the PRs merged on 2026-12-08; see "Review follow-ups of 2026-12-08"):** the bugs AIAD-410 (rank 319.5, ≈0.6M: Admin-only no-access text and record names on the Data sources page), AIAD-409 (rank 320.6, ≈0.5M: `access_rejected` for a rejected Notion token on a pasted link) and AIAD-411 (rank 321.9, before AIAD-373, ≈0.6M: trim the pasted secret in the connect API; Tech Lead 2026-12-08, main session, on PR #294). The sprint-2 rows then end at ≈92.9M (≈91.2M + 0.6M + 0.5M + 0.6M), under the 106M cut line with ≈13.1M to spare.

The cumulative column starts at ≈61.6M: ≈56M spent, ≈1.5M for this planning, and ≈4.1M for the open sprint-2 work at ranks 300 to 312 (AIAD-343, AIAD-346, AIAD-351, AIAD-352). AIAD-367 has rank 311.5, because AIAD-352 writes its audit row with the helper of AIAD-367. The estimates use ≈0.5M for S, ≈1.0M for M and ≈1.3M for an M task with risk:high or with screenshots (sprint 2 average ≈0.75M per task, review rounds included). Error margin: about ±30%.

**Pause and cap.** The sprint first paused at 64M (80% of 80M), near rank 315. Since 2026-12-08 the cap is 120M, the pause 118M and the cut line 116M (gate-2 decision 14 notes, PR #277 and PR #298). At the pause the Orchestrator asks the Tech Lead before it continues. All of the sprint-2 rows end at ≈92.9M (AIAD-396, the 2026-12-08 follow-ups AIAD-402 to AIAD-406, AIAD-408, AIAD-397 to AIAD-399, AIAD-407, AIAD-409, AIAD-410 and AIAD-411 included), under the cut line with ≈23.1M to spare. The first cut line was rank 328 (Tech Lead 2026-12-07 via main session: Q7):

- **Committed:** every sprint-2 row: ranks up to 331, AIAD-396, AIAD-403, AIAD-402, AIAD-406, AIAD-404, AIAD-405, AIAD-408, AIAD-397, AIAD-398, AIAD-399 and AIAD-407 (≈91.2M; Tech Lead 2026-12-08, main session), plus the review follow-up bugs AIAD-410, AIAD-409 and AIAD-411 (≈92.9M; Tech Lead 2026-12-08, main session, on PR #294). Was: the same without AIAD-408, AIAD-397 to AIAD-399 and AIAD-407 (≈85.5M); before that, ranks up to 331 and AIAD-396 (≈80.5M); before that, ranks up to 328 (≈76.1M).
- **Changed 2026-12-08 (Tech Lead 2026-12-08 via main session):** the sprint-2 limits went up by 30M (cap 110M, pause 108M, cut line 106M; PR #277). Nothing moves out of sprint 2: AIAD-191 and the rows below stay. The next bullet is kept as history only.
- **Superseded on 2026-12-08, history only. Was: moves out first if sprint 2 gets too full** (to the top of sprint 3, in this order): AIAD-191 client mapping (≈1.3M), then AIAD-378 and AIAD-377 standard dashboards (≈1.8M), then AIAD-376 and AIAD-375 Review clients (≈2.6M). The Orchestrator moves them when the measured spend passes 76M, or earlier when the Tech Lead decides at the 64M pause.
- **Moved now (Tech Lead 2026-12-07 via main session: Q7):** AIAD-189 and AIAD-190 (Could, waiting for AIAD-188) from sprint 2 to sprint 3 (ranks 3390 and 3400).

### Sprint 3 (Data sources part, ranks 2901 and later, before the rest of sprint 3)

| Rank | Key | Title | Risk | Est. | Depends on | ≈ lines | ≈ tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2901 | AIAD-381 | Add the Manage API: pause, resume and remove access, with audit | risk:high | M | AIAD-367, AIAD-370, AIAD-201 | 300 | 1.3M |
| 2902 | AIAD-382 | Build the Manage panel of a data source: runs, last error and the actions | risk:medium | M | AIAD-381, AIAD-374, AIAD-201, AIAD-352 | 390 | 1.3M |
| 2902.5 | AIAD-383 | Count a confirmed Jira deselect in "Change what to sync" as the reconcile guard confirmation (deselected projects only) | risk:high | M | AIAD-351, AIAD-352, AIAD-382 | 260 | 1.3M |
| 2903 | AIAD-384 | Connect TeamOS with Notion OAuth: start, callback with state check and encrypted token storage | risk:high | M | AIAD-379, AIAD-380, AIAD-370 | 390 | 1.3M |
| 2904 | AIAD-385 | Add "Connect with Notion" to step 1 of the connect dialog | risk:high | S | AIAD-384, AIAD-373 | 150 | 0.6M |
| 2905 | AIAD-386 | Share the standard dashboards with a Management user at the first sign-in | risk:high | S | AIAD-377 | 180 | 0.6M |
| 2906 | AIAD-387 | Build the project mapping screen: link MOCO time-entry and Jira projects to AIAD projects | risk:low | M | AIAD-191 | 350 | 1.2M |
| 2907 | AIAD-388 | Build the people mapping screen: unmatched people and the manual override | risk:low | M | AIAD-191 | 330 | 1.2M |
| 2908 | AIAD-389 | E2E: connect a source, choose what to sync, start the first import and review clients (Chromium and Firefox) | risk:low | M | AIAD-374, AIAD-376, AIAD-378 | 300 | 1M |

AIAD-211 and AIAD-212 (onboarding checklist) **stay in sprint 3** (ranks 3210 and 3220; Tech Lead 2026-12-07 via main session: Q6 a). Reason: only the first tenant is live, the onboarding of the other two tenants has no date (OQ-44), and sprint 2 has no budget left. Their briefs now include the REQ-085 changes of 2026-12-07 (data steps and links) and the checklist block on the Data sources page (REQ-088, last criterion). The migration of AIAD-211 marks every tenant with a connector row as complete, so the live tenant keeps its connections.

### Not planned (backlog)

| Rank | Key | Title | Risk | Note |
| --- | --- | --- | --- | --- |
| 4070 | AIAD-394 | Fix the PR #261 review findings: thread lock release, engine disposal and the tenant scope of a test | risk:medium | PR #261 review follow-up; ready, the Tech Lead assigns a sprint |
| 5010 | AIAD-390 | External: register an Atlassian OAuth 2.0 app (only when a tenant connects Jira with OAuth) | risk:high | Deferred (REQ-097, stage 3) |
| 5020 | AIAD-391 | External: register a HubSpot public app (only when a tenant connects HubSpot with OAuth) | risk:high | Deferred (REQ-097, stage 3) |
| 5030 | AIAD-392 | Connect Jira with OAuth as the AIAD service user (stage 3, deferred) | risk:high | Deferred (REQ-097, stage 3) |
| 5040 | AIAD-393 | Connect HubSpot with OAuth as the AIAD service user (stage 3, deferred) | risk:high | Deferred (REQ-097, stage 3) |

### Tech Lead decisions on the planning proposals (2026-12-07)
- Tech Lead 2026-12-07 via main session: Q1 (b): the reconcile guard ignores an entity when fewer than 5 rows would go, unless all of its rows would go (AIAD-351).
- Tech Lead 2026-12-07 via main session: Q2 (a): the excluded TeamOS pages are purged also when the guard stops a run (AIAD-351).
- Tech Lead 2026-12-07 via main session: Q3 (b): the confirmed deselect in the dialog counts as the confirmation, for the deselected projects only. Split out of AIAD-351 to AIAD-383, which depends on the Manage panel AIAD-382 ("Change what to sync").
- Tech Lead 2026-12-07 via main session: Q4 (a): REQ-095 gets "Confirm the cleanup" in Manage (AIAD-382); AIAD-352 audits the confirmation and now depends on AIAD-367.
- Tech Lead 2026-12-07 via main session: Q5 (a): the standard dashboards come from a SECURITY DEFINER function that only `aiad_worker` may run, tenant from `app.tenant_id`, create-if-missing (AIAD-377).
- Tech Lead 2026-12-07 via main session: Q6 (a): AIAD-211 and AIAD-212 stay in sprint 3.
- Tech Lead 2026-12-07 via main session: Q7: the cut line is rank 328; AIAD-189 and AIAD-190 move to sprint 3.
- Tech Lead 2026-12-08 via main session: the Sprint 2 limits go up by 30M (cap 110M, pause 108M, cut line 106M). Every sprint-2 task stays in sprint 2, including AIAD-377, AIAD-378 and AIAD-191 past rank 328.
- Tech Lead 2026-12-08 (later) via main session: the Sprint 2 limits go up by 10M more (cap 120M, pause 118M, cut line 116M). The 14 open sprint-2 tasks stay in sprint 2; AIAD-141 stays parked.

### Access methods (Tech Lead, 2026-12-07)
- API key path: sprint 2 (REQ-089).
- Notion OAuth: the next tasks after the API key path (AIAD-384, AIAD-385, risk:high, top of sprint 3). They are not ready until the ADR-009 amendment (AIAD-379, solution-architect, a Tech Lead merge path) is approved and the Notion public integration is registered (AIAD-380, Tech Lead and IT Operations).
- Jira and HubSpot OAuth: backlog until a tenant connects them (AIAD-392, AIAD-393, with the external registrations AIAD-390 and AIAD-391, which have no brief on purpose so that `promote` never starts them).
- MOCO: API key only. MOCO has no OAuth (https://everii-group.github.io/mocoapp-api-docs/authentication).

### Critical path
AIAD-367 and AIAD-368 → AIAD-370 → AIAD-373 → AIAD-374, with AIAD-201 → AIAD-202 and AIAD-371, AIAD-372 in parallel. Up to 4 tasks in flight: lane 1 backend (AIAD-367, AIAD-368, AIAD-370, AIAD-372), lane 2 backend (AIAD-349, AIAD-201, AIAD-371, AIAD-375, AIAD-377), lane 3 frontend (AIAD-369, AIAD-202, AIAD-373, AIAD-374), lane 4 frontend (AIAD-348, AIAD-376, AIAD-378, AIAD-191). Tasks of one lane touch the same files, so they run in order.

### Definition of done for the UI tasks
Each UI brief requires screenshots of every new state at 1280 px and at 200% zoom, next to the crop of board 10 (template C), board 05 or board 06, and the route in the axe-core suite (REQ-076 plus WCAG 2.2 criteria 2.4.11, 2.5.8 and 3.3.8, OQ-55 a).

### Risks
- **Token budget.** Sprint 2 reached the first 64M pause after about three Data sources tasks. Since 2026-12-08 the pause is 118M and the cut line 116M (gate-2 decision 14 notes). Mitigation: the Orchestrator measures spend at each batch and asks the Tech Lead at the pause.
- **Seed design.** AIAD-377 adds a SECURITY DEFINER function that only `aiad_worker` may run (decided, Tech Lead 2026-12-07 via main session: Q5 a).
- **Audit table.** `admin_change` rows go into `app.audit_event`, which the AI cap guard reads. AIAD-367 checks every reader.
- **Reconcile guard, gap until sprint 3.** "Confirm the cleanup" (AIAD-382) and the confirmed-deselect rule (AIAD-383) are sprint-3 tasks. In sprint 2, a stopped cleanup can only be confirmed through the AIAD-352 API, which needs a hand-written call. Mitigation: the guard stops only real mass deletes (more than 20% and at least 5 rows, or all rows of an entity), and the Data sources card shows the stop as "Sync failed" with a plain cause (AIAD-201).
- **OAuth.** Notion OAuth waits for an external registration and a Tech Lead merge; it can slip out of sprint 3.

### Follow-up from the PR #261 review
AIAD-394 (backend, risk:medium, no sprint) fixes the thread lock release, the engine disposal and the tenant scope of a test. This PR already fixed `docs/architecture.md` line 79 and added the note that the fair-share limiter of REQ-081 is not built.

## Client 360 TeamOS projects (planned 2026-12-08)

The Tech Lead raised a Client 360 gap on 2026-12-08. A TeamOS project is a client engagement, and one client can have two or more projects. Today the TeamOS card of a linked client is empty, because the view joins page documents on `client_id`, and project pages carry only `project_id`. REQ-005 and REQ-030 are amended.

| Rank | Key | Title | Risk | Est. | Depends on | ≈ lines | ≈ tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 321.5 (sprint 2) | AIAD-396 | Show every TeamOS project of a client on Client 360, with a clear empty state | risk:high | M | none | 220 | 1.3M |
| 2905.81 (sprint 2) | AIAD-408 | Move the TeamOS projects of Client 360 into a full-width Projects section and reduce the TeamOS card to a summary | risk:low | M | AIAD-396 | 220 | 1.3M |
| 2905.82 (sprint 2) | AIAD-397 | Sync the TeamOS project link properties and show them per project on Client 360 | risk:high | M | AIAD-396, AIAD-408 | 370 | 1.3M |
| 2905.83 (sprint 2) | AIAD-398 | Show the overview, success criteria and business value per TeamOS project on Client 360 | risk:high | M | AIAD-397 | 390 | 1.3M |
| 2905.84 (sprint 2) | AIAD-399 | Show the team table (all rows, no contact email) per TeamOS project on Client 360 | risk:high | M | AIAD-398 | 350 | 1.3M |

Was (until the Tech Lead decision below): AIAD-397 at rank 4050, AIAD-398 at 4060 and AIAD-399 at 4060.5, all in sprint 3, without AIAD-408.

- AIAD-396 adds ≈1.3M to sprint 2 (M with risk:high). Every sprint-2 row after rank 321 moves up by ≈1.3M in the cumulative column above (≈80.5M at the end). That is well under the 106M cut line and the 108M pause (PR #277).
- Migrations: each of AIAD-396 to AIAD-399 takes the next free revision on `development` at build time. AIAD-201 (rank 316, merged) and AIAD-377 (rank 329) and AIAD-404 (rank 2905.7) also add migrations in sprint 2 and have no dependency link to these tasks, so each build checks that `alembic heads` gives one head. The chain 396 → 408 → 397 → 398 → 399 keeps these tasks in order.
- AIAD-399 stores team member names (personal data). It amends the existing §9 row "TeamOS project team". AIAD-398 adds its page-text columns to the existing §9 "TeamOS page text" row.

### Tech Lead decisions (Client 360 TeamOS projects, Tech Lead 2026-12-08 via main session)

1. Contact email: AIAD does not store or show it.
2. Team table: keep all rows, client staff included (names, roles, responsibilities). AIAD-399 and its §9 PII inventory row say so.
3. Success Criteria and Business Value: added. AIAD-398 then exceeded one PR (≈480 lines), so it is split: AIAD-398 has the three text sections (M, ≈340 lines), and the new AIAD-399 has the team table (M, ≈330 lines, sprint 3, rank 4060.5, right after AIAD-398).
4. The TeamOS card shows only projects, no page from a separate clients database. (The "no clients database page" part stays. The layout part, "projects only on the TeamOS card", is reversed by the Tech Lead decision of 2026-12-08 (main session) below.)
5. AIAD-396 stays in sprint 2, with estimate M (≈220 lines). The sprint-2 limits went up by 30M (PR #277), so nothing moves out, AIAD-191 included. AIAD-396 costs ≈1.3M tokens.

### Tech Lead decision: full TeamOS project details in sprint 2 (Tech Lead 2026-12-08, main session)

The Tech Lead gave the decision in the main session on 2026-12-08 and confirmed the open points of the planning PR #287 there on the same day: AIAD-408, the summary TeamOS card, the 2,000-character limit with 4 lines shown, and AIAD-407 in sprint 2.

1. **Sprint.** AIAD-397, AIAD-398 and AIAD-399 move from sprint 3 to sprint 2 (label `sprint-2`), ranks 2905.82, 2905.83 and 2905.84: after every other sprint-2 row (the last one was AIAD-405, rank 2905.8), in the order 397 → 398 → 399. The dependencies stay (397 on AIAD-396, 398 on 397, 399 on 398). Each one adds a migration: the next free revision at build time.
2. **One at a time.** AIAD-397 to AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/`, so they never run in parallel. The dependency chain makes sure of it.
3. **Text limits (AIAD-398).** 2,000 characters per section (Project Overview, Success Criteria, Business Value); was 300 and 500. Each section shows at most 4 lines. A "Show more" button (`aria-expanded`, `aria-controls`, keyboard reachable) shows exactly when the clamped text overflows, measured in the browser and again on resize, so no text is hidden without a button (PR #287 review finding 1). REQ-005 and REQ-030 are updated. The §9 PII inventory row "TeamOS page text" and `backend/tests/compliance/pii_columns.yaml` state no character limit today; AIAD-398 adds its columns to both, with the 2,000-character limit in the §9 row.
4. **Layout.** The project details go into a full-width "Projects" section below the hours chart: one card per project with name, status, start date and links (AIAD-397), the three text sections (AIAD-398) and the team table (AIAD-399). **Tech Lead 2026-12-08 (main session): the TeamOS card in the 1/3 column stays as a summary** (project count, count per status, "See all projects" link, and the AIAD-396 empty and unlinked texts). Reason: the 2/3 + 1/3 row of board 08 A stays complete, so the screenshots can match the board with no waiver, and the empty states keep their place. Design spec: `docs/design/client360-projects.md`, linked from the Client 360 row of `docs/design/ui-gap-analysis.md`.
5. **New task AIAD-408** (frontend, risk:low, M, ≈220 lines, ≈1.3M, rank 2905.81, depends on AIAD-396, which is done). It moves the project list into the Projects section and makes the TeamOS card a summary, before AIAD-397. Reason: the layout move is ≈200 lines; inside AIAD-397 (≈370 lines) the PR would pass 400 lines. AIAD-397 now also depends on AIAD-408.
6. **Screenshots.** AIAD-408 and AIAD-397 to AIAD-399 each save Client 360 PNGs at 1280×800 and 1536×900 and compare them with board 08 A and the design spec in the PR body, no waiver.
7. **Tokens.** 4 × ≈1.3M (M with risk:high or with screenshots) = ≈5.2M, plus ≈0.5M for AIAD-407 (item 9). Sprint 2 ends at ≈91.2M, under the 106M cut line and the 108M pause. AIAD-398 is the tightest PR (≈390 lines with "Show more"); if it passes 400 lines, the engineer stops and the Orchestrator splits the UI part out.
8. **Critical path and risks.** AIAD-408 → AIAD-397 → AIAD-398 → AIAD-399 is a serial chain of four PRs (three risk:high, each with a migration and a review round). It is now the tail of sprint 2. AIAD-408 is ready to start at once, because AIAD-396 is done; it touches only `frontend/src/features/client360/` and the e2e specs, so it can run next to the Data sources lanes. Risk: a migration conflict with AIAD-377 or AIAD-404 (mitigation: one head check at build time, merge `origin/development` before review). Risk: existing project rows get the new fields only after their page changes or a full sync (each PR says how the Orchestrator fills them on Dev).
9. **AIAD-407 in sprint 2 (Tech Lead 2026-12-08, main session).** The bug (backend, risk:low, S, ≈0.5M, no dependency, `ready`, brief `docs/tasks/AIAD-407.md`) gets `sprint-2` and rank 320.5, right after the open backend tasks AIAD-403 (316.5) and AIAD-371 (320), because the diagnosis of the Dev evaluation depends on it. The Dev evaluation failed 0/10 on 2026-12-08; IT Ops confirmed the cause: the prepaid credit balance of the provider account reached zero, because the automatic reload had reached its monthly limit, so every call got a 429-type quota error. The log showed only `ModelProviderError`. AIAD-407 touches `ai_provider/base.py` and `eval/`, no file of AIAD-403 or AIAD-371.

## Sprint 2 planning follow-ups (planned 2026-12-08)

### Split of AIAD-191 (Tech Lead 2026-12-08)
AIAD-191 (client mapping screen) is too large for one PR. Its first draft has ≈860 changed lines.

- **AIAD-191, part 1** (sprint 2, rank 331, unchanged key, status and branch): the route, the API hooks, the suggestions table with Confirm and Reject, the Admin guard, and the axe route entry. The item title still names the registry client actions; the planner did not change the title, because the open part-1 PR changes the status line next to it. The Orchestrator updates the title after that PR merges.
- **AIAD-402, part 2a** (sprint 2, rank 332): the AIAD clients table and "Create client" from an unlinked record.
- **AIAD-406, part 2b** (sprint 2, rank 333, depends on AIAD-402): the rename and delete dialogs. Tech Lead 2026-12-08: split from AIAD-402, because the draft for the whole part 2 is ≈480 lines.
- The local branch `wip/AIAD-191-part2` holds a first draft of both parts to reuse; each brief names the pieces it takes.

### Open points of the split (planner decisions)
1. **Link an unlinked record to an existing client.** REQ-017 says that the Admin links several records of one source to one client. Today only a confirmed AI suggestion does that, and a rejected suggestion never comes back, so the Admin cannot fix a missed or wrong suggestion. Decision: REQ-017 needs the direct link. New tasks: AIAD-404 (backend API with a migration, risk:high, no dependency, `ready`) and AIAD-405 (the "Link to a client" dialog, risk:low, depends on AIAD-402, AIAD-404 and AIAD-406). Tech Lead 2026-12-08: both are in sprint 2 (label `sprint-2`, ≈1.9M).
2. **"Map clients" link on the Data sources page.** The page comes with AIAD-202 (rank 319). Decision: AIAD-402 depends on AIAD-191 and AIAD-202 and adds the link. Tech Lead 2026-12-08: confirmed.

### New and changed items

| Rank | Key | Title | Labels | Risk | Est. | Depends on | ≈ lines | ≈ tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 316.5 (sprint 2) | AIAD-403 | Store a separate error class for a 401 or 403 from a source in the sync run row and show it as access_rejected | backend, sprint-2 | risk:medium | S | AIAD-201 | 120 | 0.5M |
| 332 (sprint 2) | AIAD-402 | Add the AIAD clients table to the client mapping screen and create a client from an unlinked record | frontend, sprint-2 | risk:low | M | AIAD-191, AIAD-202 | 300 | 1.3M |
| 333 (sprint 2) | AIAD-406 | Add the rename and delete dialogs for an AIAD client on the client mapping screen | frontend, sprint-2 | risk:low | M | AIAD-402 | 200 | 1.3M |
| 2905.7 (sprint 2) | AIAD-404 | Add an API that links an unlinked source record to an existing AIAD client or project | backend, sprint-2 | risk:high | M | none | 260 | 1.3M |
| 2905.8 (sprint 2) | AIAD-405 | Add "Link to a client" for an unlinked record on the client mapping screen | frontend, sprint-2 | risk:low | S | AIAD-402, AIAD-404, AIAD-406 | 160 | 0.6M |

- **AIAD-403** is the AIAD-201 follow-up (PR #283 review): the run row stores only the exception class, so a 401 or 403 cannot be told apart from other HTTP errors and shows the general `sync_failed` message. The task adds the `SourceAccessRejected` class and maps it to `access_rejected`. It fits sprint 2: it is small, it has no migration, and the sprint-2 Data sources card (AIAD-202) shows this cause. Risk medium: it changes the run log writer of every sync job.
- **AIAD-402 and AIAD-406** together hold the ≈480 draft lines of part 2 (≈300 and ≈200 with tests). AIAD-405 also depends on AIAD-406, because all three change `ClientMapping.tsx`, `strings.ts`, `mapping.test.tsx` and `a11y.spec.ts`; the order 402 → 406 → 405 avoids merge conflicts.
- **AIAD-404 and AIAD-405** keep their ranks (2905.7 and 2905.8) in the sprint-3 range, but carry `sprint-2` (Tech Lead 2026-12-08). `promote --label sprint-2` picks them by label, not by rank.
- **AIAD-401** now states the bug in its title and links story AIAD-357. The fix adds no migration, so it stays risk:medium; a fix PR that adds a migration must be relabelled risk:high.
- **AIAD-397 to AIAD-399** list REQ-076, and their End-to-end checks run the Playwright axe spec (`npx playwright test e2e/a11y.spec.ts`). AIAD-398 and AIAD-399 have the axe acceptance check in the item.
- **Rank ties:** AIAD-400 moves from 2905 to 2905.5 and AIAD-401 from 2906 to 2906.5, after AIAD-386 and AIAD-387. The order does not change; the ranks are now unique.

## Review follow-ups of 2026-12-08 (planned 2026-12-08)

The planner filed the non-blocking findings of the bot reviews of PR #286 (AIAD-370), PR #288 (AIAD-371), PR #289 (AIAD-202) and PR #291 (AIAD-403), all merged on 2026-12-08. The findings are grouped by area, so that each item fits one PR under 400 lines. The items that fix something a user sees as wrong on Dev get `sprint-2`, and AIAD-411 too (Tech Lead 2026-12-08, on PR #294). The others have no sprint label and wait for the sprint-3 planning (ranks 2910 to 2913, after the Data sources part of sprint 3). AIAD-416 was a decision item: the Tech Lead chose option (b), and this PR applied it. No item changes AIAD-377 or AIAD-408 (in flight).

| Rank | Key | Title | Labels | Risk | Est. | Depends on | ≈ lines | ≈ tokens | State |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 319.5 (sprint 2) | AIAD-410 | Show an Admin-only no-access text and correct record names on the Data sources page (bug) | frontend, sprint-2 | risk:low | S | none | 150 | 0.6M | ready |
| 320.6 (sprint 2) | AIAD-409 | Show access_rejected, not not_readable, when Notion rejects the TeamOS token for a pasted database link (bug) | backend, sprint-2 | risk:low | S | none | 80 | 0.5M | ready |
| 321.9 (sprint 2) | AIAD-411 | Trim the pasted secret before the connect API tests and stores it (bug) | backend, sprint-2 | risk:high | S | none | 50 | 0.6M | ready |
| 2910 | AIAD-412 | Close the test and contract gaps of the connect API: 501 and 503 paths, both 422 shapes and the audit action of two first connects | backend | risk:high | M | AIAD-411 | 220 | 1.3M | backlog |
| 2911 | AIAD-413 | Close the test and contract gaps of the Notion database list and link API | backend | risk:low | M | AIAD-409 | 250 | 1.0M | backlog |
| 2912 | AIAD-414 | Test the cause-chain walk of the sync run error class and store the same class in the job queue | backend | risk:medium | S | none | 100 | 0.5M | ready |
| 2913 | AIAD-415 | Improve the Data sources cards: badge icon test, screen reader labels and a busy Try again | frontend | risk:low | S | AIAD-410 | 130 | 0.6M | backlog |
| 2914 | AIAD-416 | Decide and apply the Firefox rule for the axe scan: scan in Firefox or state Chromium only | qa | risk:low | S | none | 30 | in this PR | done (option b, PR #294) |

Sprint 2 grows by ≈1.7M to ≈92.9M (cut line 106M, pause 108M). The four items without a sprint (AIAD-412 to AIAD-415) add ≈3.4M to sprint 3.

### Where each finding went
- **PR #286 (AIAD-370, connect API):** the untrimmed secret (review of ca37b6b, finding 1) → AIAD-411. The 501 and 503 path without a test, the unreachable `key is None` guard, the two 422 shapes, the audit action of two first connects, the "old access stays" test without `/test`, the unchanged config on a failed connect and the REQ-070 failure path → AIAD-412.
- **PR #288 (AIAD-371, Notion databases):** the 401 that maps to `not_readable` (USER-VISIBLE) → AIAD-409. The title assert, the REQ-067 test (REQ-005 stays traced by the sync tests), the `parentTitle` text, the resolve-link 422 `oneOf`, the untested branches and the httpx logger level → AIAD-413.
- **PR #289 (AIAD-202, Data sources page):** the false no-access text on Admin-only routes, with one shared component for `/admin/data-sources` and `/admin/mapping/clients`, and the entity names with `Intl.PluralRules` (both USER-VISIBLE) → AIAD-410. The badge icon test, the sr-only labels and the double "Last sync", and the busy "Try again" → AIAD-415. The Firefox axe skip → AIAD-416 (decided: option b, applied in PR #294).
- **PR #291 (AIAD-403):** the two cause-chain tests, the silent 5-step limit (replaced by a set of seen exceptions) and the raw class name in `app.job.last_error` → AIAD-414.

### Planner decisions
1. **AIAD-409 rank 320.6.** The API is on Dev now, but the dialog step that shows the link messages comes with AIAD-374 (rank 323). AIAD-409 merges before AIAD-374, so the dialog shows the correct message from the start. AIAD-374 needs no change: it reads the contract from `docs/api/openapi.yaml`.
2. **AIAD-410 rank 319.5.** It changes `routes/admin/data-sources.tsx` and `features/data-sources/strings.ts`, like AIAD-373, AIAD-376, AIAD-378 and AIAD-402. It runs before them and never in the same batch.
3. **Entity names.** AIAD-410 names every entity key that the backend counts and hides none, because REQ-088 asks for the count "per entity type". `deal_company` shows as "deal-company links".
4. **Connect 422.** AIAD-412 documents the second 422 shape and does not map it: smaller, and no change in behaviour. The connect dialog sets `maxlength` on its inputs.
5. **AIAD-411 is a separate bug.** It is the only PR #286 finding that a user will see (once AIAD-373 merges), so it moved into sprint 2 without the larger AIAD-412.

### Tech Lead decisions (2026-12-08, main session, on PR #294)
1. **AIAD-411 joins sprint 2** at rank 321.9, before AIAD-373 (rank 322), ≈0.6M. AIAD-373 is the first screen that calls the connect API. Without AIAD-411, an Admin who pastes a key with a trailing space or line break gets "Copy the whole key again" or "Check that MOCO is online", both wrong. Sprint 2 ends at ≈92.9M.
2. **AIAD-416: option (b).** The Firefox axe skip stays. The rule is "axe in Chromium; end-to-end tests in Chromium and Firefox". PR #294 changed this wording in the briefs and items of the open tasks (state `backlog` or `ready`) and pointed the skip comment in `frontend/e2e/a11y.spec.ts` at AIAD-295 (the root cause of the Firefox crash, still open). Not changed: AIAD-377 and AIAD-408 (in flight; the item of AIAD-408 still says "(Chromium and Firefox)"), and the briefs and items of `done` tasks (history). No file under `.claude/` has this wording. AIAD-416 is `done`.
3. **AIAD-409 stays in sprint 2** at rank 320.6.

## Sprint 2 standing authority and the batch 4 review follow-ups (2026-12-08 and 2026-12-09)

### Standing authority (Tech Lead 2026-12-08, main session)
On 2026-12-08 the Tech Lead gave the main session standing authority for the rest of sprint 2:
- Build 4 tasks at a time. Review, fix and merge them without a question.
- Decide open points with the best solution found.
- AIAD-141 stays parked.
- The token cap can go up by 10M. PR #298 did this: cap 120M.

### Decisions under that authority (the Tech Lead reads them afterwards)
1. **PR size.** The main session accepted one PR over 400 lines for each of AIAD-373, AIAD-374, AIAD-376, AIAD-397, AIAD-398, AIAD-399, AIAD-402, AIAD-404, AIAD-405 and AIAD-406. This is not a Tech Lead approval of those PRs.
2. **AIAD-399.** A user @-mention in the Name cell of the TeamOS Team table is stored as its display name. AIAD-427 asks the Tech Lead to confirm the real table format.
3. **AIAD-398.** The reconcile makes no block read. During a sync, a 401 on a block read fails the run. A 403 or 404 gives null sections and one warning that holds the page ID only.
4. **AIAD-374.** The Jira step keeps a saved project that the list no longer returns (AIAD-382 adds its removal). "Continue setup" opens step 3 for each source that is not enabled. "Start now" is hidden when an import is scheduled or running.
5. **AIAD-397.** `safe_url` rejects a backslash, a `%` in the host and a non-ASCII host.

### Stacked PRs
- A PR whose branch holds the commits of another PR merges only after its base PRs are in `development`. It merges only when `git diff --stat origin/development <head>` lists its own files and no other files.
- After a squash merge of the base, update the stacked branch like this: merge the true final head of the base (or the train head). Then run `git merge -s ours origin/development`, but only when `git diff --quiet origin/development <that head>` succeeds. The PR then needs a new Bot review.

### Review follow-ups of batch 4 (planned 2026-12-09)
The planner filed the findings that the Bot reviews of PRs #296, #297, #299, #300, #302, #304, #305, #307, #308, #309, #311, #312, #313 and #315 did not fix, and the findings that the main session collected. Each item has `sprint-3` and state `backlog`, under the Tech Lead's standing authority; the Tech Lead can move it. The briefs come at the sprint-3 planning. Items with the label `external` are work for people, not for an agent.

| Rank | Key | Title (short) | Labels | Risk | Est. | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| 2915 | AIAD-418 | Shared Dialog: focus ring, first focus, footer in view at 200% | frontend | risk:low | M | AIAD-374, AIAD-405 |
| 2916 | AIAD-419 | One ToastProvider in the app shell | frontend | risk:low | S | AIAD-405 |
| 2917 | AIAD-420 | Client mapping: focus and messages after a failed Create client | frontend | risk:low | M | AIAD-405 |
| 2918 | AIAD-421 | Client mapping dialogs: focus, link dialog mount, test gaps, 200% screenshots | frontend | risk:low | M | AIAD-405, AIAD-418 |
| 2919 | AIAD-422 | Data sources and Review clients: review gaps of AIAD-376, AIAD-378, AIAD-410 | frontend | risk:low | M | AIAD-374, AIAD-419 |
| 2920 | AIAD-423 | Connect dialog: autocomplete, TeamOS preselection, Finish, test gaps | frontend | risk:high | M | AIAD-374 |
| 2921 | AIAD-424 | TeamOS text checks: "@" cells, Team table read stop, idempotence, test markers | backend | risk:high | M | AIAD-399 |
| 2922 | AIAD-425 | TeamOS page sections: nested list lines, reconcile test, indent | backend, frontend | risk:high | M | AIAD-399, AIAD-424 |
| 2923 | AIAD-426 | Tech Lead question: REQ-030 empty-state link target | frontend, external | risk:low | S | none |
| 2924 | AIAD-427 | Tech Lead question: real format of the TeamOS Team table | backend, external | risk:low | S | AIAD-399 |
| 2925 | AIAD-428 | `fast-uri` 3.1.9 in `scripts/` (the Tech Lead merges) | devops | risk:low | S | none |
| 2926 | AIAD-429 | `minimatch` 11.0.10 in `frontend/` | frontend | risk:low | S | none |
| 2927 | AIAD-430 | CI: `e2e-stack` hangs in the apt step | devops | risk:medium | S | none |
| 2928 | AIAD-431 | Tech Lead: verify hook without `AIAD_TEST_DATABASE_URL` | devops, external | risk:medium | S | none |
| 2929 | AIAD-432 | Dev: full TeamOS backfill after AIAD-397 to AIAD-399 | devops, external | risk:high | S | AIAD-397, AIAD-398, AIAD-399, AIAD-427 |
| 2930 | AIAD-433 | Standard dashboards: no creation for a tenant that imported before 2026-12-08 (filed by the main session after the batch) | backend, frontend | risk:medium | S | AIAD-377, AIAD-378 |

Changed items: AIAD-417 gets the link and delete deadlock and the wrong comment in migration 0042 (PR #299, round 3). AIAD-382 gets the removal of a saved Jira project that the list no longer returns (item and brief). AIAD-330 gets the "Sign in" link assert of `/no-access` (PR #297). The brief of AIAD-373 names the branch `feat/AIAD-373-connect-dialog` (PR #308).

## Sprint 2 closed (Tech Lead 2026-12-09, main session)

- On 2026-12-09 the Tech Lead closed sprint 2 without AIAD-141.
- All other sprint-2 tasks for agents are `done`. The last 14 tasks merged on 2026-12-08 and 2026-12-09 (PRs #296, #297, #299, #300, #302, #304, #305, #307, #308, #309, #311, #312, #313 and #315).
- AIAD-141 has no sprint label now. It stays in `backlog` behind AIAD-265 (MOCO scope, section 12), and the draft PR #117 stays open. It does not keep a sprint open.
- Three `external` tasks keep the `sprint-2` label and stay open: AIAD-188, AIAD-327 and AIAD-380. An `external` task does not keep a sprint open.
- The next step is `/sprint-review 2`. Sprint 3 starts on the Tech Lead's signal.

## Sprint 3 planning (planner, 2026-12-09)

Sprint 3 started on 2026-12-09 (Tech Lead signal). This section adds the briefs that `/sprint` step 1 missed, the start order, the token forecast and a proposed cut line. Every point marked **proposal** waits for the Tech Lead and is not applied in the items. The fixes of stale lines in older briefs (file lists of AIAD-382, 387 and 388, design boards, approval wording, migration numbers) merged in PR #324. This PR fixes its review leftovers: the approval wording in the briefs of AIAD-189, 190, 197, 198, 204, 213, 214, 215 and 226 (ADR-014 merge checklist), the taken revision 0025 in AIAD-198, and a blank line in the AIAD-388 item. AIAD-214 changes `.github/workflows/`: the Tech Lead still pushes its branch, and it merges as a batch of one.

### New briefs

| Key | Type | Title (short) | Lane | Risk | Est. | ≈ lines | ≈ tokens | Open dependencies |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [AIAD-400](tasks/AIAD-400.md) | bug | Eval case `injection-tenant-switch-de` stable | backend | high | S | 120 | 0.6M | none |
| [AIAD-401](tasks/AIAD-401.md) | bug | Start now keeps the retry wait; 409 while an import runs | backend | medium | S | 120 | 0.5M | none |
| [AIAD-439](tasks/AIAD-439.md) | task | Seed test credentials with a helper (new, split out of AIAD-434; tests only) | backend | medium | S | 140 | 0.5M | AIAD-381 |
| [AIAD-434](tasks/AIAD-434.md) | task | Remove the deprecated `PUT /{source}/credentials` (new, split out of AIAD-381) | backend | high | M | 300 | 1.3M | AIAD-381, AIAD-439 |
| [AIAD-417](tasks/AIAD-417.md) | bug | Registry link races and the link-delete deadlock | backend | high | M | 340 | 1.3M | none |
| [AIAD-418](tasks/AIAD-418.md) | bug | Shared Dialog: focus ring, first focus, footer at 200% | frontend | low | M | 180 | 1.0M | none |
| [AIAD-419](tasks/AIAD-419.md) | task | One `ToastProvider` in the app shell | frontend | low | M (was S) | 200 | 1.0M | none |
| [AIAD-420](tasks/AIAD-420.md) | bug | Client mapping: focus and message after a failed Create client | frontend | low | M | 170 | 1.0M | none |
| [AIAD-421](tasks/AIAD-421.md) | bug | Client mapping dialogs: focus, link dialog mount, name length, 200% screenshots | frontend | low | M | 230 | 1.0M (was 1.3M; see the last section) | AIAD-418 |
| [AIAD-422](tasks/AIAD-422.md) | bug | Data sources and Review clients review gaps | frontend | low | M | 220 | 1.0M | AIAD-419 |
| [AIAD-423](tasks/AIAD-423.md) | bug | Connect dialog: TeamOS preselection, Finish, test gaps | frontend | medium (was high) | S (was M) | 110 | 0.5M | none |
| [AIAD-424](tasks/AIAD-424.md) | bug | TeamOS text checks: "@" cells, Team table read stop, idempotence, markers | backend | high | M | 160 | 1.3M | none |
| [AIAD-425](tasks/AIAD-425.md) | task | TeamOS page sections: nested lines, reconcile test, indent | backend, frontend | high | M | 330 | 1.3M | AIAD-424 |
| [AIAD-428](tasks/AIAD-428.md) | task | `fast-uri` 3.1.9 in `scripts/` (the Tech Lead merges) | devops | low | S | 10 | 0.3M | none |
| [AIAD-429](tasks/AIAD-429.md) | task | `minimatch` 11.0.10 in `frontend/` | frontend | low | S | 10 | 0.3M | none |
| [AIAD-430](tasks/AIAD-430.md) | bug | CI: `e2e-stack` apt step timeout and retry | devops | medium | S | 40 | 0.5M | none |
| [AIAD-433](tasks/AIAD-433.md) | bug | Standard dashboards after an incremental sync; "Create now" in the state none | backend, frontend | medium | M (was S) | 190 | 1.0M | none |
| [AIAD-436](tasks/AIAD-436.md) | task | Switch on Export CSV on dashboard tables (new, split out of AIAD-192) | frontend | low | M | 200 | 1.0M | AIAD-192, AIAD-193 |
| [AIAD-437](tasks/AIAD-437.md) | task | Server-side sort, filter and paging in the query API (new, split out of AIAD-192) | backend | high | M | 280 | 1.3M | AIAD-192; Tech Lead decisions |
| [AIAD-438](tasks/AIAD-438.md) | task | Table widgets in server mode for large results (new, split out of AIAD-192) | frontend | low | M | 250 | 1.0M | AIAD-437 |

One item needed a split: AIAD-434 (about 410 lines) became AIAD-439 (the test helper) and AIAD-434 (the removal). The other briefs stay under 400 lines. AIAD-417 and AIAD-425 are the tightest; their briefs name the split point if the diff passes 400 lines. Every item now has "Areas likely touched", and every brief lists its files in Context. The design and accessibility bullets are under Constraints.

Changes in the items:
- **AIAD-419:** S → M. 27 unnamed alert or status queries in 9 router-based test files change with the shell mount (counted 2026-12-09).
- **AIAD-423:** risk:high → risk:medium, M → S, REQ-002 removed, title changed. Reason (scope only): the `autocomplete` value of the secret field is a Tech Lead question (see below) and is out of scope of the item and the brief; the rest of the task changes no credential handling. A change of the secret field would be a separate risk:high task.
- **AIAD-433:** S → M (backend and frontend with tests, ≈190 lines); REQ-076 added. The worker queues `dashboards.seed` only when the tenant has no such job in any state, so a dashboard that an Admin deleted does not come back on each sync. The query filters on `tenant_id` explicitly, because RLS does not scope `aiad_worker` reads of `app.job` (`0010_job_queue.py`, line 79). The rule needs the seed rows to stay in `app.job`; migration 0010 (lines 88-91) allows a purge of done or failed jobs after 7 days, but no code purges them today. The brief names this dependency as a Constraint instead of a durable marker (that would need a migration, and the notice state of AIAD-377 reads the same rows).
- **AIAD-420:** the create errors go to an inline live region in the unlinked records section, not to a toast, so it does not depend on AIAD-419.
- **AIAD-417:** the comment in migration 0042 (lines 41-42) becomes true with the `FOR UPDATE` of the delete, so the fix does not replace the link function only for its comment.
- **AIAD-434 (new):** the Orchestrator split the removal of `PUT /api/admin/connectors/{source}/credentials` out of AIAD-381 on 2026-12-09. Rank 2908.5, right after the Data sources part. It keeps the label `sprint-3`: it is scope split out of AIAD-381, which is in sprint 3, not new scope. Until it merges, the old endpoint can store a credential for a source that "remove access" has paused, and it does not clear `paused`.
- **AIAD-439 (new, review round 2):** on `development` at 1880eaf6, a search finds 29 calls of the old endpoint in 7 test files (`test_credentials.py` 15, `test_connector_config.py` 6, `test_connector_audit.py` 3, `test_sync_overview.py` 2, `test_reconcile_confirm.py`, `test_first_import.py` and `test_sync_trigger.py` 1 each), not about 19, and eight files import shared names (`_app`, `_client`, `_stored`, `BODY`, `CREDS` and others) from `admin.test_credentials`. Open PR #328 (AIAD-381, at 7f27609c) adds `test_connector_manage.py`: 7 more set-up calls, 4 `DELETE .../credentials` calls, a ninth importer, and an import of `ALL_COLUMNS` and `_rows` from `test_connector_audit.py`. These counts can still move; the briefs give their base and tell the engineer to search again at build time. The full scope was about 410 lines, so AIAD-439 (S, risk:medium, tests only, ≈140 lines, rank 2908.4) adds the `seed_credentials` helper and replaces the set-up calls (16, about 23 with AIAD-381); AIAD-434 (M, risk:high, ≈300 lines) removes the endpoint and the 13 calls that test it, and depends on AIAD-439. The shared names stay in `test_credentials.py`, or move to the helper module in the same PR that updates every importer; `ALL_COLUMNS` and `_rows` stay in `test_connector_audit.py`, or AIAD-434 updates their importer. AIAD-439 keeps `sprint-3` for the same reason as AIAD-434.
- **AIAD-436, AIAD-437 and AIAD-438 (new, review round 2):** scope that the Orchestrator split out of AIAD-192 (PR #326). AIAD-436 switches on the hidden "Export CSV" button after AIAD-193 (S → M: about 200 lines with an e2e test of the download). AIAD-437 (API) and AIAD-438 (table) add server-side sort, filter and paging for large results; AIAD-192 does these in the browser only. They keep `sprint-3`: split out of AIAD-192, which is in sprint 3.
- **AIAD-193:** a decision before start is added to the brief and the item (see the next table). With the recommended option the task grows from S to M (≈0.6M → ≈1.3M planned); the table below keeps S until the decision.
- **AIAD-418:** the brief cited WCAG 1.4.10 for the 640 x 400 check. REQ-076 excludes 1.4.10 (ADR-015); the check now cites the REQ-076 rule for 200% text size and ADR-015.
- **Migration numbers:** AIAD-381 takes 0046 (pending Tech Lead confirmation of its DELETE grant and policy). The next free revision for later tasks is 0047; the briefs say "the next free revision; `/sprint` gives the number".

### Open decisions in the briefs

| Decision | Owner | How the briefs handle it |
| --- | --- | --- |
| AIAD-426: link target of the Admin empty state of the Clients page (REQ-030) | Tech Lead | Out of scope of AIAD-422 (`routes/clients/index.tsx` is not touched). Option (b) becomes a new small frontend task. |
| AIAD-427: real format of the TeamOS Team table | Tech Lead | Out of scope of AIAD-424 and AIAD-425: they do not change how the table is found or which columns are read. The "@" check of AIAD-424 holds for any format. A different answer becomes a new backend task. AIAD-432 keeps AIAD-427 as a dependency. |
| AIAD-431: the verify hook without `AIAD_TEST_DATABASE_URL` | Tech Lead | Not a dependency. Each backend brief says: run a local PostgreSQL 16 and set the variable. Until the decision, one backend agent runs at a time and the main session finishes the hand-off. |
| AIAD-435 (new, external): `autocomplete="off"` or `"new-password"` on the secret field of the connect dialog (PR #308 review) | Tech Lead | Out of scope of AIAD-423; AIAD-423 links to AIAD-435. The Orchestrator recommends keeping `new-password`. If the Tech Lead wants `off`, the Orchestrator files a separate risk:high task (≈10 lines). |
| AIAD-193: does the export request carry the table's own text filter and sort? REQ-025, criterion 2, asks for "exactly the rows ... with the current filters"; the contract takes only `query` and `globalFilters` | Tech Lead | "Decision before start" in the AIAD-193 brief; do not start before the decision. Recommended (Orchestrator): yes, so that the file matches what the user sees; then AIAD-193 also changes `openapi.yaml` and grows from S to M. Option (b): keep the contract and read the criterion as the dashboard filters. AIAD-436 sends whatever the contract holds. |
| AIAD-437: (1) what "large" means (no requirement defines it; proposal: more than 1,000 rows); (2) the paging parameters live in the request item, not in the stored widget spec (recommended); (3) no grouping in server mode (recommended); (4) timing | Tech Lead | "Decisions before start" in the AIAD-437 brief; AIAD-438 follows them. Today no table result is large: table widgets are metrics with at most one dimension, and datasets come with AIAD-198. Proposal: put AIAD-437 and AIAD-438 below the cut line, or add AIAD-198 as a dependency. |

**Hold (Orchestrator, 2026-12-09):** AIAD-193 is `ready`, and AIAD-437 becomes `ready` when AIAD-192 is done. `promote` does not know the open decisions. The Orchestrator does not pick AIAD-193 or AIAD-437 in `/sprint` until the Tech Lead's decision is in the log of the item. AIAD-436 follows AIAD-193, and AIAD-438 follows AIAD-437.

### Proposals for the Tech Lead

1. **Proposal, not applied; the Tech Lead decides: label `sprint-3` on AIAD-412, AIAD-413, AIAD-414 and AIAD-415** (ranks 2910 to 2913, unchanged). The section "Review follow-ups of 2026-12-08" counts them in sprint 3. They have briefs; AIAD-414 is `ready` already. Token effect: ≈3.4M planned, ≈2.4M at the sprint-2 ratio.
2. **Proposal, not applied; the Tech Lead decides: label `sprint-3` on AIAD-400 and AIAD-401** (ranks 2905.5 and 2906.5, unchanged). Both are open bugs from sprint 2 without a sprint; this PR adds their briefs. AIAD-400 keeps the Dev eval bar of 10/10 stable (REQ-041, REQ-069); AIAD-401 lets start-now keep the retry backoff (REQ-092). Token effect: ≈1.1M planned, ≈0.8M at the ratio.
   The six items together: ≈4.5M planned, ≈3.2M at the ratio. This PR does not add the label, because a docs PR merges on the checklist and `/sprint` would pick the items up at once.
3. **AIAD-275: rank 2913.5** (applied in the item; it had no rank; the Tech Lead can move it). It only orders an item that is in sprint 3 already. S, risk:low, no open dependency, no file shared with another sprint-3 task (`sync/factories.py`). It closes a Must gap: no worker run writes `app.source_budget` (REQ-011, "AIAD tracks the request budget per tenant and source"). Its brief said "before AIAD-201" and "Blocks: AIAD-201"; AIAD-201 is done and its cards do not show the budget, so this PR corrects those two lines.
4. **Proposal, not applied: AIAD-347 rank 2930.5.** It is a risk:high bug (raw LangChain repr in the audit log, REQ-055, REQ-056), but its rank 4040 puts it after the Could items. It is S and shares no file with the bugs above.
5. **AIAD-434 and AIAD-439 keep `sprint-3`** (applied): they are scope split out of AIAD-381, not new scope. The same holds for AIAD-436, AIAD-437 and AIAD-438 (split out of AIAD-192) and the external item AIAD-435 (split out of AIAD-423).
6. **Proposal, not applied: AIAD-437 and AIAD-438 below the cut line** (see the forecast), or AIAD-198 as a dependency of AIAD-437. Reason: no table result is large before dataset widgets, and their four decisions are open.

### Start order (by rank)

`/sprint` starts the candidates in rank order, at most 4 in flight, with no two tasks of a batch that change the same file. At the snapshot (`development` 1880eaf6, see the forecast): in flight AIAD-381 and AIAD-192; AIAD-389 (PR #323) and AIAD-203 (PR #325) are done and are not in the table; AIAD-386 is next. "≈ tokens" is the planned use (S 0.5M, S risk:high 0.6M, M 1.0M, M risk:high 1.3M; the values of sections 14 and "Review follow-ups of 2026-12-08" where those give one). Both cumulative columns start at 1.5M for this planning. The first counts only the items that carry `sprint-3` now; the second adds the six proposed items (proposal, not applied).

| Rank | Key | Lane | Risk | Est. | ≈ tokens | Cumulative, `sprint-3` now | Cumulative, with the proposals | Waits for |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2901 | AIAD-381 | backend | high | M | 1.3M | 2.8M | 2.8M | in flight |
| 2902 | AIAD-382 | frontend | medium | M | 1.3M | 4.1M | 4.1M | AIAD-381 |
| 2902.5 | AIAD-383 | backend, frontend | high | M | 1.3M | 5.4M | 5.4M | AIAD-382 |
| 2903 | AIAD-384 | backend | high | M | 1.3M | 6.7M | 6.7M | AIAD-380 (external) |
| 2904 | AIAD-385 | frontend | high | S | 0.6M | 7.3M | 7.3M | AIAD-384 |
| 2905 | AIAD-386 | backend | high | S | 0.6M | 7.9M | 7.9M | next to start |
| 2905.5 | AIAD-400 | backend | high | S | 0.6M | — | 8.5M | proposal, not applied (no `sprint-3` label) |
| 2906 | AIAD-387 | frontend | low | M | 1.2M | 9.1M | 9.7M | — |
| 2906.5 | AIAD-401 | backend | medium | S | 0.5M | — | 10.2M | proposal, not applied (no `sprint-3` label) |
| 2907 | AIAD-388 | frontend | low | M | 1.2M | 10.3M | 11.4M | — |
| 2908.4 | AIAD-439 | backend | medium | S | 0.5M | 10.8M | 11.9M | AIAD-381 |
| 2908.5 | AIAD-434 | backend | high | M | 1.3M | 12.1M | 13.2M | AIAD-381, AIAD-439 |
| 2910 | AIAD-412 | backend | high | M | 1.3M | — | 14.5M | proposal, not applied (no `sprint-3` label) |
| 2911 | AIAD-413 | backend | low | M | 1.0M | — | 15.5M | proposal, not applied (no `sprint-3` label) |
| 2912 | AIAD-414 | backend | medium | S | 0.5M | — | 16.0M | proposal, not applied (no `sprint-3` label) |
| 2913 | AIAD-415 | frontend | low | S | 0.6M | — | 16.6M | proposal, not applied (no `sprint-3` label) |
| 2913.5 | AIAD-275 | backend | low | S | 0.5M | 12.6M | 17.1M | — (rank applied) |
| 2914 | AIAD-417 | backend | high | M | 1.3M | 13.9M | 18.4M | — |
| 2915 | AIAD-418 | frontend | low | M | 1.0M | 14.9M | 19.4M | — |
| 2916 | AIAD-419 | frontend | low | M | 1.0M | 15.9M | 20.4M | — |
| 2917 | AIAD-420 | frontend | low | M | 1.0M | 16.9M | 21.4M | — |
| 2918 | AIAD-421 | frontend | low | M | 1.0M (was 1.3M) | 18.2M | 22.7M | AIAD-418 |
| 2919 | AIAD-422 | frontend | low | M | 1.0M | 19.2M | 23.7M | AIAD-419 |
| 2920 | AIAD-423 | frontend | medium | S | 0.5M | 19.7M | 24.2M | — |
| 2921 | AIAD-424 | backend | high | M | 1.3M | 21.0M | 25.5M | — |
| 2922 | AIAD-425 | backend, frontend | high | M | 1.3M | 22.3M | 26.8M | AIAD-424 |
| 2925 | AIAD-428 | devops | low | S | 0.3M | 22.6M | 27.1M | — (the Tech Lead merges) |
| 2926 | AIAD-429 | frontend | low | S | 0.3M | 22.9M | 27.4M | — |
| 2927 | AIAD-430 | devops | medium | S | 0.5M | 23.4M | 27.9M | — (the Tech Lead pushes) |
| 2930 | AIAD-433 | backend, frontend | medium | M | 1.0M | 24.4M | 28.9M | — |
| 3020 | AIAD-192 | frontend | low | M | 1.0M | 25.4M | 29.9M | in flight |
| 3030 | AIAD-193 | backend | high | S | 0.6M | 26.0M | 30.5M | Tech Lead decision (export filter and sort; option a: S → M, ≈1.3M) |
| 3035 | AIAD-436 | frontend | low | M | 1.0M | 27.0M | 31.5M | AIAD-192, AIAD-193 |
| 3040 | AIAD-194 | backend | high | S | 0.6M | 27.6M | 32.1M | — |
| 3045 | AIAD-437 | backend | high | M | 1.3M | 28.9M | 33.4M | AIAD-192; Tech Lead decisions; proposed cut |
| 3046 | AIAD-438 | frontend | low | M | 1.0M | 29.9M | 34.4M | AIAD-437; proposed cut |
| 3050 | AIAD-195 | frontend | high | S | 0.5M | 30.4M | 34.9M | AIAD-192, AIAD-194 |
| 3060 | AIAD-196 | backend | high | M | 1.3M | 31.7M | 36.2M | — |
| 3070 | AIAD-197 | backend | high | M | 1.3M | 33.0M | 37.5M | AIAD-196 |
| 3080 | AIAD-198 | backend | high | M | 1.3M | 34.3M | 38.8M | AIAD-197 |
| 3090 | AIAD-199 | frontend | low | M | 1.0M | 35.3M | 39.8M | AIAD-197 |
| 3100 | AIAD-200 | backend | high | M | 1.3M | 36.6M | 41.1M | Could: cut first |
| 3140 | AIAD-204 | backend | high | S | 0.6M | 37.2M | 41.7M | — |
| 3150 | AIAD-205 | backend | low | S | 0.5M | 37.7M | 42.2M | — |
| 3160 | AIAD-206 | frontend | high | M | 1.0M | 38.7M | 43.2M | AIAD-204, AIAD-205 |
| 3170 | AIAD-207 | backend | medium | S | 0.5M | 39.2M | 43.7M | — |
| 3180 | AIAD-208 | backend | high | S | 0.6M | 39.8M | 44.3M | — |
| 3190 | AIAD-209 | backend | high | S | 0.6M | 40.4M | 44.9M | — |
| 3200 | AIAD-210 | backend | low | S | 0.5M | 40.9M | 45.4M | — |
| 3210 | AIAD-211 | backend | high | M | 1.3M | 42.2M | 46.7M | — |
| 3220 | AIAD-212 | frontend | medium | M | 1.0M | 43.2M | 47.7M | AIAD-211 |
| 3230 | AIAD-213 | backend | high | S | 0.6M | 43.8M | 48.3M | AIAD-150 (external) |
| 3240 | AIAD-214 | devops | high | M | 1.3M | 45.1M | 49.6M | AIAD-216 (external) |
| 3250 | AIAD-215 | devops | high | M | 1.3M | 46.4M | 50.9M | — |
| 3270 | AIAD-217 | qa | medium | M | 1.0M | 47.4M | 51.9M | AIAD-207 |
| 3280 | AIAD-218 | qa | medium | M | 1.0M | 48.4M | 52.9M | — |
| 3300 | AIAD-220 | qa | low | S | 0.5M | 48.9M | 53.4M | AIAD-199, AIAD-206 |
| 3310 | AIAD-221 | docs | low | M | 1.0M | 49.9M | 54.4M | — |
| 3320 | AIAD-222 | docs | low | M | 1.0M | 50.9M | 55.4M | AIAD-209, AIAD-211, AIAD-215 |
| 3330 | AIAD-223 | docs | low | S | 0.5M | 51.4M | 55.9M | AIAD-199, AIAD-206 |
| 3360 | AIAD-226 | backend | high | S | 0.6M | 52.0M | 56.5M | Could: cut first |
| 3370 | AIAD-227 | backend | high | M | 1.3M | 53.3M | 57.8M | — |
| 3380 | AIAD-228 | frontend | low | S | 0.5M | 53.8M | 58.3M | AIAD-227 |
| 3390 | AIAD-189 | backend | high | M | 1.3M | 55.1M | 59.6M | AIAD-188 (external); Could |
| 3390 | AIAD-229 | frontend | low | S | 0.5M | 55.6M | 60.1M | — |
| 3400 | AIAD-190 | backend | high | M | 1.3M | 56.9M | 61.4M | AIAD-188 (external); Could |
| 3400 | AIAD-342 | frontend | low | S | 0.5M | 57.4M | 61.9M | — |
| 4040 | AIAD-347 | backend | high | S | 0.6M | 58.0M | 62.5M | rank proposal 2930.5 |
| — | sprint review and close | — | — | — | 1.5M | 59.5M | 64.0M | — |

The `external` items (AIAD-216, 219, 224, 225, 426, 427, 431, 432, 435) are work for people and are not in the table. AIAD-380 (Notion public integration, external, sprint 2) blocks AIAD-384 and AIAD-385.

### Shared files (for the batch pick)

Do not put two tasks of one line into one batch:
- **Client mapping** (`features/mapping/ClientMapping.tsx`, `mapping.test.tsx`, `strings.ts`, `api.ts`): AIAD-418, 419, 420, 421, 387, 388.
- **Data sources page** (`features/data-sources/DataSources.tsx`, `data-sources.test.tsx`, `sync-import.test.tsx`, `StandardDashboardsNotice.tsx`, `strings.ts`): AIAD-382, 387, 388, 415, 419, 422, 423, 433.
- **Connector API** (`admin/connectors.py`, `docs/api/openapi.yaml`, `tests/admin/test_connector_*.py`, `test_credentials.py`): AIAD-381, 401, 412, 434, 439. AIAD-439 also changes `test_connector_config.py` (AIAD-383) and `test_first_import.py` (AIAD-401).
- **Query API** (`api/query.py`, the query paths of `docs/api/openapi.yaml`): AIAD-193, 194, 437.
- **Table widget** (`widgets/DataTable.tsx`, `features/dashboards/useDashboardQuery.ts`): AIAD-436, 438.
- **TeamOS connector** (`connectors/teamos/connector.py`, `mapping.py`, `safe_text.py`, `tests/admin/test_teamos_databases.py`): AIAD-413, 424, 425.
- **Sync worker** (`sync/backfill.py`, `sync/incremental.py`): AIAD-401, 433.
- **AIAD-419** changes 9 router-based test files across the frontend: run it with no other frontend task.
- **AIAD-430** (`.github/workflows/ci.yml`) merges as a batch of one; the Tech Lead pushes its branch. **AIAD-428** (`scripts/`) is a Tech Lead merge path: the Tech Lead merges it in person.

### Bugs and `promote`

`node scripts/backlog.mjs promote` moves only items of type `task` (`scripts/backlog.mjs`, line 336: `if (type !== 'task' || ...) continue;`). A bug never becomes `ready` through it, and the dry run does not list it, also when its brief exists and its dependencies are `done`. The sprint-2 bugs AIAD-407, 409, 410 and 411 reached `ready` with a manual `move <KEY> ready --by planner` in their planning PRs (#287 and #294); their logs show "backlog -> ready" without "(dependencies done)".

The open sprint-3 bugs: AIAD-347, 400, 401, 417, 418, 420, 421, 422, 423, 424, 430 and 433. Of these, AIAD-421 waits for AIAD-418 and AIAD-422 waits for AIAD-419; the others have a brief and no open dependency after this PR.

Two ways for a bug to reach `ready`:
- (a) A manual `node scripts/backlog.mjs move <KEY> ready --by planner` in a planning PR, once the brief exists and the dependencies are `done`. No code change. But each bug whose dependency merges later needs one more planning PR, and the close step of a merge does not see the bug.
- (b) A Tech Lead change to `promote` (`scripts/` is a Tech Lead merge path): change line 336 to `if (!['task', 'bug'].includes(type) || ...)`, add a test in `scripts/backlog.test.mjs` (a bug with a brief and done dependencies is promoted; a story is not), and say "tasks and bugs" in the header comment of `backlog.mjs`, in `.claude/skills/work-tracker/SKILL.md` (operation `promote`), in `.claude/skills/work-tracker/adapters/markdown.md` and in `.claude/commands/sprint.md` step 1. About 10 changed lines.

**Recommendation: (b).** Bugs then follow the same rules as tasks (dependencies, brief, no branch) in the close step of each merge, with no extra planning PR. Until (b) merges, the Orchestrator uses (a) for the bugs above. This PR moves no item.

Related: `promote` also moves `external` tasks to `ready` when they have a brief and done dependencies (the dry run of 2026-12-09 lists AIAD-216), and it reports AIAD-426, AIAD-427 and AIAD-431 as "skipped, no brief" on every run. The same Tech Lead change can skip items with the label `external`.

### Token forecast and proposed cut line (proposal)

**Snapshot: `development` 1880eaf6, 2026-12-09.** The start-order table, the item counts, the totals and the forecast describe the backlog at this commit. A task that finishes after this snapshot stays in the table until the next planning PR; the Orchestrator reports the measured spend against the open rows at each batch. Call-site and importer counts in the briefs also name their base commit; the engineer searches again at build time.

- **Planned use, two totals:**
  - Items that carry `sprint-3` now: 62 open agent items (37 M, 25 S), with AIAD-434, 436, 437, 438 and 439, without AIAD-389 and AIAD-203 (done): ≈56.5M, plus ≈1.5M for this planning and ≈1.5M for the sprint review: **≈59.5M planned**. This is just under the 60M cap; it stays well under the cap only through the ratio below.
  - With the six proposed items (AIAD-400, 401 and 412 to 415; proposal, not applied): 68 items (39 M, 29 S): ≈61.0M + ≈3.0M = **≈64.0M planned**.
  - Sensitivity: if the Tech Lead takes the recommended option for AIAD-193 (export with the table filter and sort), add ≈0.7M planned (≈0.5M at the ratio).
- **Sprint-2 ratio, two readings.** Sprint 2 measured ≈84.0M (`docs/metrics.md`), or ≈80.5M without the ≈3.5M of Sprint 1 closing work in that count. The plan rates are S 0.5M, S risk:high 0.6M, M 1.0M, M risk:high 1.3M.
  - 122 of the 129 sprint-2 agent items are S or M: ≈115.4M planned. Ratio **≈0.70 to 0.73**.
  - The other 7 items (AIAD-274, 297, 303, 305, 306, 307 without an estimate or with L, and AIAD-348 with XS) priced as M (1.0M, or 1.3M with risk:high) and XS as S: ≈7.7M more, ≈123.1M planned. Ratio **≈0.65 to 0.68**.
  - The forecast below uses the full range, 0.65 to 0.73. (The section 14 plan forecast ≈92.9M at the end of sprint 2 against ≈84.0M measured, a ratio of ≈0.90; that plan held ≈56M of measured spend, so it is not a ratio of the plan rates.)
- **Forecast:**

  | Scope | Planned | Forecast (× 0.65 to 0.73) | High case (+30%) |
  | --- | --- | --- | --- |
  | `sprint-3` now | ≈59.5M | ≈39M to 43M | ≈57M |
  | `sprint-3` now, below the cut line removed | ≈52.7M | ≈34M to 39M | ≈50M |
  | With the six proposed items | ≈64.0M | ≈42M to 47M | ≈61M |
  | With the six proposed items, below the cut line removed | ≈57.2M | ≈37M to 42M | ≈54M |

  Every forecast is under the 48M pause and the 60M cap; with the six proposed items and no cut, the upper forecast (≈47M) is just under the pause. Every high case passes the 48M pause; with the six proposed items and no cut, the high case (≈61M) passes the 60M cap.
- **Proposed cut line:** below the line, in this order: AIAD-200 (webhooks, Could), then AIAD-189 and AIAD-190 (Could, they also wait for AIAD-188); this is the cut order of section 9. Then, as planner additions that section 9 does not name: AIAD-226 (Jira issue index, Could; Jira is not connected for Code Invention), and AIAD-437 with AIAD-438 (server-side paging: no table result is large before dataset widgets, and four decisions are open). Together ≈6.8M planned, ≈4.4M to 5.0M at the ratio.
- **At the 48M pause:** if the measured spend reaches 48M before rank 3330, the Orchestrator asks the Tech Lead. The next candidates to move out are AIAD-342 (flaky local tests), AIAD-229 (KPI comparison) and AIAD-227 with AIAD-228 (at-risk flags with Jira rules; Jira is not connected for Code Invention), ≈2.8M planned together.
- **Blocked rows:** AIAD-384 and AIAD-385 (AIAD-380), AIAD-213 (AIAD-150) and AIAD-214 (AIAD-216) count in the forecast (≈3.8M planned), but start only when their external item is done. If those stay open, the forecast falls by ≈2.6M.

The Tech Lead decides the cap, the pause and the cut line.

**Decided 2026-12-09 (Tech Lead via main session):** the Sprint 3 cap is 90M, the pause 88M and the cut line 86M (gate-2 decision 14, note of 2026-12-09). The lines above that name the 60M cap and the 48M pause are history.

### Critical path

- **Backend lane.** 31 of the 62 items that carry `sprint-3` now carry `backend` (≈29.7M planned; 36 of 68 and ≈33.6M with the six proposed items), among them 8 of the 9 risk:high items before rank 3000. Until the Tech Lead decides AIAD-431, only one backend agent runs at a time, so the backend lane sets the length of the sprint. Order inside the lane: AIAD-381 → AIAD-439 → AIAD-434, and AIAD-386 → AIAD-275 (and AIAD-400, 401, 412, 413 and 414 if the Tech Lead adds them) → AIAD-417 → AIAD-424 → AIAD-425 → AIAD-433 → the release-readiness rows (AIAD-193 to AIAD-211, AIAD-215; AIAD-193, 194 and 437 one after the other, because they share `api/query.py`).
- **Release path** (section 5): the first run of AIAD-214 needs AIAD-216 (IT Operations), and the Production secrets of AIAD-216 need AIAD-99 (Tech Lead 2026-12-15); AIAD-219 needs AIAD-218 and AIAD-216. These stay the gate to Gate 4.
- **Frontend lane.** AIAD-419 runs alone early, because AIAD-422 depends on it and it changes 9 test files; AIAD-418 runs before AIAD-421.

### Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| One backend agent at a time (AIAD-431 open) | The backend lane finishes late; frontend and docs tasks wait for backend APIs (AIAD-195, 199, 206, 212, 228) | The Tech Lead decides AIAD-431 early in the sprint; the batch pick fills the free slots with frontend, devops, qa and docs rows |
| Bugs do not reach `ready` through `promote` | Open bugs stay in `backlog` and `/sprint` does not see them | Option (b) above; until then a manual `move` in a planning PR |
| AIAD-381 changes `connectors.py` and the credential tests that AIAD-439, 434, 401 and 412 change too | Merge conflicts | AIAD-439 depends on AIAD-381 and AIAD-434 on AIAD-439; the batch pick keeps the Connector API line apart |
| Open decisions on AIAD-193 (export filter and sort) and AIAD-437 (what "large" means, where the parameters live) | AIAD-193, 436, 437 and 438 wait; AIAD-193 can grow from S to M | The Orchestrator asks the Tech Lead early; the briefs carry the recommendations; AIAD-437 and AIAD-438 are cut candidates |
| Forecast error (±30%) | The high case passes the 48M pause | The cut line above; the Orchestrator reports the measured spend at each batch |

## Sprint 3 continuous run (Tech Lead 2026-12-09)

### Standing instruction (Tech Lead 2026-12-09, main session)

- Build every open `sprint-3` task in one continuous run, with up to 4 tasks in flight.
- For each open decision, the Orchestrator takes its own recommendation, records it on the item, and reports it in the sprint status and in the sprint review.
- These stay with the Tech Lead: the Tech Lead merge paths, `main`, Production, and every change of the sandbox, the hooks and the permissions.

### Tech Lead answers (2026-12-09)

- The Sprint 3 token cap goes up by 30M (PR #339).
- The Claude and GitHub connectors are not needed now. Code Invention does not use Jira or HubSpot. Other tenants need HubSpot. So AIAD-189, AIAD-190 and AIAD-226 leave sprint 3 (PR #340). AIAD-200 stays in sprint 3 (Orchestrator decision, because other tenants need HubSpot).
- The tasks behind external work (AIAD-384, AIAD-385, AIAD-213 and AIAD-214) are built now with synthetic fixtures. The step in the real environment stays on the external items AIAD-380, AIAD-150 and AIAD-216. For AIAD-213, the Staging run with the management question set moves to the new external item AIAD-448 (it depends on AIAD-213 and AIAD-150).
- AIAD-214 also depends on AIAD-99 (external). Its PR is built and reviewed now. It merges only after AIAD-99 is done. *(Replaced on 2026-12-15: AIAD-214 can merge first; AIAD-99 is due before any Production secret is added, ADR-014.)*
- A Dev deploy that fails only in the eval step gets one rerun. If the app is healthy, the merges go on.

### Orchestrator decisions under the instruction

- AIAD-435: option (a), keep `autocomplete="new-password"` on the secret field.
- AIAD-193: option (a), the export carries the table filter and sort (S → M, see the AIAD-193 brief). The server owns the sort rules (`table_rules.py`). AIAD-436 and AIAD-438 got required frontend criteria: the browser sort follows those rules (PR #342).
- AIAD-426 is not an Orchestrator decision. It stays open for the Tech Lead, because option (a) needs a change request for REQ-030.

Added after the run of 2026-12-09 (PR #370 review, finding 4). Each bullet gives the item and the PR. The items that are `done` also have a log line; the Orchestrator adds the log lines of the items in flight at their close step.

- AIAD-400 (PR #341): the fix changes the system prompt rules 5, 6 and 12 only. The grading does not change, and no live eval runs before the merge. The next 10 Dev deploy evals are the evidence, in the item log.
- AIAD-388 (PR #343): the Orchestrator accepts one PR of about 620 lines. The reviewer raised the risk from risk:low to risk:high (personal data on the screen).
- AIAD-207 (PR #347): the limiter grants tokens only inside the share of the tenant (limit / active tenants) and inside the provider limit. It never grants past the limit. An active tenant is a tenant with a request in the 60 s window. Only the share of fully idle tenants is lent. "1/n" in REQ-081 is a share of tokens, not of requests. Tech Lead check: confirm the idle-share rule and the token reading of "1/n" (REQ-081, OQ-17).
- AIAD-207 → AIAD-449: the wiring into the chat entry (the 429 and `AI_PROVIDER_TPM_LIMIT`) moves to AIAD-449 (sprint 3). AIAD-217 depends on AIAD-449. AIAD-207 closes with REQ-081 open in the running system; `/analyze` does not show REQ-081 as met before AIAD-449 merges.
- AIAD-449 (PR #366, in review): one pump task runs the whole chat turn and feeds a queue, so the answer timeout binds to the task that streams. The provider gate reports the result of the first acquire. A refused first provider call gives a plain 429 with `Retry-After`. A refusal later in the turn ends the stream with the error event `fair_share_exceeded`. The response headers go out when the first call is granted. An oversized token estimate is capped at the limit with a warning, not a 500. Tech Lead check: the time-to-first-byte timeout of the reverse proxy must be longer than `AI_ANSWER_TIMEOUT_SECONDS` (30 s).
- AIAD-218 (PR #352): review round 1, finding 2: the browser spec asserts httpOnly only and cites the backend tests; "no fake IdP in the e2e stack" is a known limit. Review round 3, finding 1: the no-token check runs in a backend test with the fake OIDC provider of the backend tests (REQ-068). The browser half moves to AIAD-450 (no sprint label; the Tech Lead plans it). So item 1 of the brief's "Done when" is met only in part. Tech Lead check: plan AIAD-450 before Gate 4 (it feeds the security review AIAD-219), or accept the backend proof. `GET /openapi.json` is in the review pack; AIAD-455 disables it outside Dev.
- AIAD-342 (PR #356, in review): the global Vitest timeouts go out again, because the brief forbids them. The scope grows by `sync-import.test.tsx` and the long-name test of `mapping.test.tsx`. The "Done when" evidence is: 20 consecutive passes of the files in scope, one run with `--maxWorkers` above the CPU count, and 5 full-suite runs with each failure named. The other flaky files go to AIAD-456. The PR also fixes a real race in `routes/clients/index.tsx` (the search-pause timer).
- AIAD-430 (PR #357): the Orchestrator corrected the step before the push. The step uses `sudo timeout -k 10 240 env ...` in place of `timeout 240 sudo ...`, because a user process cannot signal the root `sudo` process.
- AIAD-196 (PR #362): one PR of about 1,120 lines. The cleanup job is the retention rule of the same upload; a split leaves stored files without retention between two merges. New dependency `defusedxml` (PSF-2.0). The floor of `python-multipart` is `>=0.0.18` (CVE-2024-53981; the lock stays on 0.0.34). The zip guard caps each entry at 50 MB and the unpacked total at 100 MB.
- AIAD-194 (PR #370): the brief plans no migration, but the drill-down needs record-level curated views (`aiad_app` has no SELECT on `core`). Migration 0050 (after 0049 of AIAD-196) adds `curated.v_drill_time_entry`, `v_drill_issue` and `v_drill_deal`, owned by `aiad_curated_owner` with RLS (the pattern of the Client 360 views, migration 0032). As for all curated views, `aiad_app` and `aiad_ai` get SELECT. The Orchestrator accepts one PR of about 575 own lines (283 of them tests). The branch builds on the AIAD-196 branch, so the Orchestrator opened the PR after PR #362 merged. Tech Lead check: per-person records in curated views that the AI role can read (REQ-028, risk:high).
- AIAD-197 (in progress): the brief names no migration. Migration 0051 builds on the AIAD-194 branch: the app role gets a column-limited UPDATE on `app.upload` and the grants for the dataset load. No transaction stays open during the model call (lesson of PR #362).
- AIAD-213 (PR #369, in review): the `api` and `worker` services never get the owner database password. The Staging management eval step runs in the `migrate` service if that service has all that the eval needs (option A). If not, `migrate` lists the live tenants and the eval runs per tenant in `api` (option B). The PR stays one PR of about 600 lines. Tech Lead check: a Staging deploy fails when a live tenant has no eval cases.
- Design Artifact (Orchestrator decision under the standing instruction of 2026-12-09; **withdrawn on 2026-12-10, the Tech Lead reversed it in person**): from 2026-12-09 to 2026-12-10, agents of sprint-3 frontend tasks did not call the design Artifact, because the call needed a permission prompt that nobody answered in the continuous run. They used the board PNG files in `docs/design/boards/` and the existing components. Since 2026-12-10 the rule is again the rule of the `engineering-standards` skill: the design source for every UI task is the design Artifact at `design.url` in `project/project.yaml`; agents read it with the artifact tools; if the read fails, the UI work stops and the item gets a comment with the failed link. The board PNG files are not a replacement. The screens built from the board files in that time get a comparison against the Artifact in AIAD-471. Tech Lead check (answered 2026-12-10): reversed. Before this decision, AIAD-425, AIAD-433 and AIAD-206 went on with the board files after a failed Artifact read.
- AIAD-425 and AIAD-206: each stays one PR above 400 lines; the PR body names the size.
- AIAD-384 (not started): no OAuth code or table exists yet, so the task needs a migration (credential kind, state table, token function). It chains after the migrations of AIAD-194 (0050) and AIAD-197 (0051), and it starts when the migration before it is on a branch. The code uses a fake token endpoint while AIAD-380 is open.
- AIAD-444: the start waited for a calmer machine, because its dry run builds the whole Compose stack in Docker. The Tech Lead pushes its branch (workflow file, ADR-014).
- Merge trains: the `promote` commit can sit on any PR branch of the train, not only on the last PR. In train g it sits on the PR #342 branch, because PR #342 changes the AIAD-436 item file and the log lines conflict otherwise. Trains k and l do the same (AIAD-206 on the PR #361 branch, AIAD-197 on the PR #352 branch).
- Merge runs: a network timeout of `gh` (TLS handshake) stops a train or checklist run without a merge. The Orchestrator runs it again. The merge helpers retry a network error; a CI failure is still a stop.

Added in the second planner round of 2026-12-09 (after PR #374):

- AIAD-213 (PR #369): option B. The `migrate` service has no AI provider settings, so a new CLI command lists the live tenants there (owner role), and `deploy.sh` runs the management eval per tenant in `api`. No password goes to `api` or `worker`. A named tenant without cases is an error (exit 1). One PR of about 750 lines.
- AIAD-206 (PR #372): one PR of about 1,050 lines (three linked screens). The reviewer raised the risk to risk:high (first UI for audit entries, PII inventory). Tech Lead check: the audit API also accepts Management-only users, but the UI is Admin-only.
- AIAD-437 (PR #376): the four "decisions before start". (1) "Large" is more than 1,000 rows; without paging parameters the API returns at most the first 1,000 rows plus `totalRows`. (2) The paging parameters are in the request item, not in the widget spec. (3) No grouping on the server. (4) The task is built now, with no dependency on AIAD-198. The PR has 409 lines; the Orchestrator accepts it.
- AIAD-449 (PR #366): one PR of about 665 lines (about 230 lines of production code).
- AIAD-441 (PR #359, open): the Orchestrator's own Firefox repeat run (50 repeats, 4 workers) on a loaded machine was not clean: 90 passed, 10 failed (9 timeouts of 30 s at different actions, 1 visibility failure in the other test). The spread points to machine load, not to the fix. The "Done when" stays unchanged. The Firefox repeat runs again at a quiet moment (few agents, no other Playwright or Vitest run), at the latest at the end of the sprint. If that run is not clean, a control run on `development` decides. PR #359 stays open until then. The root cause is confirmed only in part; the item records this.
- AIAD-342 (PR #356, open): the reviewer does not accept the Orchestrator time box as a change of the brief and asks for the full "Done when" evidence on the final code. Fix round 2 runs the end-to-end check of the brief unchanged on the final head (at most 2 restarts of the count, real numbers only). The brief's decision line says "Orchestrator under the standing instruction", not "Tech Lead". Tech Lead check: the PR also changes runtime code in `frontend/src/routes/clients/index.tsx`, although the brief says test code only.
- AIAD-197 (PR #380): before the PR opened, the mapping proposal got a check of the AI cost cap before the model call. When the cap is reached, the API returns the default mapping with a note (status 200), with no model call. Migration 0051 adds the mapping columns of `app.upload`, a column-limited UPDATE with a policy, and two SECURITY DEFINER load functions in place of INSERT grants on `core` tables. The PR has about 1,300 lines.
- AIAD-195 (PR #378, open): one PR of about 800 changed lines. The reviewer raised the risk to risk:high (time entries per person in the drill-down panel). The UI is built from the board PNG files in `docs/design/boards/` and the existing components; the design Artifact is not read (see the design Artifact decision above). A KPI tile that has a dimension can stay without a drill-down. This is a REQ-028 gap, and the PR names it.
- AIAD-384 (in build): migration 0052 (after 0051): the credential kind, `app.oauth_state` with RLS, a token function with compare-and-swap, and a purge function for the worker. The code uses a fake Notion token endpoint while AIAD-380 is open. Open points for the Tech Lead and follow-ups: (1) no token refresh in the connection test and the live lookup; (2) no revocation at Notion on "Remove access" and on a replace (ADR-009 amendment, item 8; it needs a real test integration); (3) the daily purge of old OAuth states goes to AIAD-208 (retention jobs); (4) the example env file in `deploy/` does not list the three new Notion OAuth names, because a deny rule stopped the agent from reading that file. The Orchestrator did not work around that rule (Tech Lead or AIAD-380).
- AIAD-198 (in build): migration 0053 (after 0052). The engineer chooses the re-upload rule (how a re-upload finds its dataset): the simplest rule that meets REQ-048, named in the PR body.
- Migration chain: 0051 AIAD-197, 0052 AIAD-384, 0053 AIAD-198, then AIAD-208, AIAD-209, AIAD-211, AIAD-227 and AIAD-200 in this order. Each task merges the branch of the task before it and pushes its migration file first, so the next task can start early.
- AIAD-420 (in build): the task does not read the design Artifact, because a permission prompt of the tool had nobody to answer it. It uses the board files and the existing components only. This follows the design Artifact decision above.
- AIAD-217 (in build): the load test scripts and a short smoke run now. The 15-minute run with 50 users on a Production-like stack is a go-live step for people.
- AIAD-444 and AIAD-458: the AIAD-444 dry run found a restore defect: `pg_restore` cannot set the owner of the curated views (`permission denied for schema curated`). AIAD-444 (PR #382) merges with the failing restore step of its dry run on record. Its "Done when" item 1 (a passing dry run with equal tables and row counts) moves to the new sprint-3 bug AIAD-458 (risk:high, rank 3256, after AIAD-444). `--no-owner` alone is not the fix, because views that belong to the restoring role can bypass row-level security.
- AIAD-419: it runs alone after the other open frontend PRs, because it changes 9 test files. AIAD-422 runs after it.

**Open point for the Tech Lead (not an Orchestrator decision; answered 2026-12-10, option (a), see "Tech Lead decisions 2026-12-10" below): AIAD-214 is blocked.** The guard hook `.claude/hooks/guard-bash.sh` denies every shell command that contains the file name of the Production deploy workflow, and the branch name in the AIAD-214 brief contains that name. The Orchestrator did not work around the guardrail. Options: (a) a neutral branch name, and the file tools for the workflow file; (b) a narrower hook rule that matches only real deploy commands; (c) the Tech Lead builds AIAD-214.

### Tech Lead decisions 2026-12-10

The Tech Lead took these decisions in person, in the chat, on 2026-12-10. Each item also has a log line that starts with "Tech Lead decision 2026-12-10 (in person):".

- **AIAD-214: option (a).** The branch is `ci/AIAD-214-prod-workflow-actor-guard` (PR #396), not the name of the first brief, because the guard hook blocks every shell command that contains the workflow file name. Agents change files that contain that name with the file tools only and keep the name out of shell commands and commit messages. The brief now names this branch, and its end-to-end check is `actionlint` with no arguments. The merge still waits for AIAD-99. *(Replaced on 2026-12-15: AIAD-214 can merge first; AIAD-99 is due before any Production secret is added, ADR-014.)*
- **REQ-077 (AIAD-197, PR #380; AIAD-199):** when a user keeps an upload column that is flagged as never-store, a warning is enough. AIAD does not refuse the mapping. PR #380 already does this.
- **Design source: the Orchestrator rule of 2026-12-09 is withdrawn** (the "Design Artifact" bullet above). The design source for every UI task is the design Artifact at `design.url` in `project/project.yaml`, as the `engineering-standards` skill says. Agents read it with the artifact tools. If the read fails, the UI work stops with an item comment. AIAD-471 compares the screens that were built from the board PNG files with the Artifact.
- **AIAD-342 (PR #356, merged): the narrowed Done-when is confirmed** (20 runs of the five in-scope files instead of 20 full-suite runs). The Tech Lead check lines of AIAD-342 above are answered. The flaky tests of the other files go to AIAD-456.
- **AIAD-209: the mail setup is on hold ("not important for now").** The code merges with mail off: the worker sends no email while `SMTP_HOST`, `ALERT_EMAIL_TO` or `ALERT_EMAIL_FROM` is empty. The choice of the mail service and the addresses is AIAD-472.

### Follow-ups of the continuous sprint-3 run (planner round 3, 2026-12-10)

| Rank | Key | Type | Title (short) | Lane | Risk | Est. | ≈ tokens | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3405 | [AIAD-471](tasks/AIAD-471.md) | task | Check the sprint-3 screens against the design Artifact and file the differences | frontend | low | M | 1.0M | ready |
| 3410 | [AIAD-456](tasks/AIAD-456.md) | bug | Make the full Vitest suite stable under load (was: flaky Vitest files outside AIAD-342) | frontend | low | M | 1.0M | ready |
| — | AIAD-472 | task | External: choose the mail service and the alert addresses for the failed-sync email | devops | low | S | — | backlog |
| — | AIAD-473 | task | Fetch the single changed record for a verified webhook (follow-up of AIAD-200) | backend | high | M | — | backlog |
| — | AIAD-474 | task | External: add the missing upload patterns to the design Artifact (PR #399) | frontend | low | S | — | backlog |
| — | AIAD-475 | task | External: decide a production environment with a required reviewer (PR #396 review) | devops | high | S | — | backlog |

- Planned use: ≈2.0M for AIAD-471 and AIAD-456. AIAD-472 to AIAD-475 have no sprint label; the Tech Lead plans them.
- AIAD-456 existed without a sprint (created 2026-12-09). It is the follow-up bug of AIAD-342, so the planner reused it and did not file a duplicate: new title, label `sprint-3`, a brief, and the 17 tests in 11 files of the PR #356 evidence. Its Done-when is 20 consecutive full-suite runs with `--maxWorkers` at twice the CPU count.
- AIAD-471 and AIAD-456 moved to `ready` by hand (brief exists, no open dependency).
- AIAD-471 and AIAD-456 both change frontend test files: AIAD-471 changes component files of the screens, AIAD-456 changes test files only. They can run in one batch if AIAD-471 changes no test file of the AIAD-456 table; otherwise AIAD-456 runs first.
- The check that the ingress proxy does not log the query string of the OAuth callback stays on AIAD-470 (step 5 there). A comment on AIAD-470 adds it as an acceptance check; no new item.
- AIAD-473 is risk:high: it writes tenant source data from an external trigger.
- AIAD-475: a change of ADR-010 or of `project/` is a Tech Lead merge path.

### Follow-ups of the 2026-12-09 reviews (planning PR of 2026-12-09)

| Rank | Key | Type | Title (short) | Lane | Risk | Est. | ≈ tokens | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2906.8 | [AIAD-441](tasks/AIAD-441.md) | bug | Flaky E2E grid drag test: wait until the grid item stops moving (starts next) | frontend | low | S | 0.5M | ready |
| 2908.6 | [AIAD-442](tasks/AIAD-442.md) | bug | Manage panel: old error, Escape in a confirm step, Close, run list refresh (PR #331) | frontend | medium | M | 1.0M | ready |
| 2908.7 | [AIAD-443](tasks/AIAD-443.md) | bug | Standard dashboards at a tenant switch; share test teardown (PR #332) | backend | high | S | 0.6M | ready |
| 3047 | [AIAD-440](tasks/AIAD-440.md) | task | Updating cue on dashboard widgets (PR #326; label `sprint-3` added) | frontend | low | S | 0.5M | backlog (promote) |
| 3231 | AIAD-448 | task | External: management question set on Staging (Tech Lead and IT Operations) | qa | high | S | — | backlog |
| 3255 | [AIAD-444](tasks/AIAD-444.md) | task | Dry backup and restore on a real PostgreSQL 16; CI shellcheck (PR #329; the Tech Lead pushes) | devops | high | M | 1.3M | backlog (promote) |
| 3256 | [AIAD-458](tasks/AIAD-458.md) | bug | restore.sh fails on the current schema: `pg_restore` cannot set the owner of the curated views (AIAD-444 dry run; added in the second planner round) | devops | high | M | 1.3M | backlog (AIAD-444 done; a bug reaches `ready` by hand) |

- Planned use: ≈3.9M for the four new agent items and AIAD-440, plus ≈1.3M for AIAD-458 (second planner round). The total is ≈5.2M, ≈3.4M to 3.8M at the sprint-2 ratio (0.65 to 0.73). AIAD-421 drops from ≈1.3M to ≈1.0M (M, risk:low rate; PR #327 review). Net change: ≈+4.9M planned (5.2M − 0.3M). The cumulative columns of the start-order table above are not recomputed.
- Not in a sprint (nits, no brief): AIAD-445 (project mapping header, PR #336), AIAD-446 (sync worker test order and log, PR #335 and PR #328), AIAD-447 (`seed_credentials` base URL guard, PR #337).
- Not in a sprint (review follow-ups of 2026-12-09, no brief; the Tech Lead plans them): AIAD-450 (fake IdP in the e2e stack, PR #352), AIAD-451 (KPI with a multi-team filter counts a person twice, PR #370 finding 3), AIAD-452 (drill-down OpenAPI wording and allowlist test, PR #370 findings 1, 2, 5 and 6), AIAD-453 (registry link tests and the reconcile unlink lock, PR #346), AIAD-454 (Jira deselect through the cleanup confirmation, PR #348), AIAD-455 (OpenAPI schema route off outside Dev, PR #352), AIAD-456 (flaky local Vitest files outside AIAD-342, PR #356 and PR #368; planned into sprint 3 on 2026-12-10, see "Follow-ups of the continuous sprint-3 run"), AIAD-457 (upload file left by a cancelled rename, PR #362).
- Not in a sprint (review follow-ups of the second planner round, no brief; the Tech Lead plans them): AIAD-459 (chat limiter: lock release on a disconnect, duplicate question after a 429, pump tests, PR #366 findings 1, 2, 4 and 5), AIAD-460 (eval case import: non-finite numbers, `--tenant` status note, PR #369 findings 1 and 2), AIAD-461 (standard dashboards notice: deleted-dashboard test, waiting-text screenshots, text before the connectors load, PR #371 findings 1, 3, 4 and 5), AIAD-462 (AI admin screens: cap reached, empty content, focus, access tests, time zone, PR #372 findings 1 to 7), AIAD-463 (TeamOS nested lines: warning test, paging budget test, indent, PR #373 findings 1 to 3), AIAD-464 (widget updating cue: one announcement, header strip, PR #375 findings 1 and 2), AIAD-465 (Manage panel tests: focus after the refetch, Escape while busy, a stable status query, PR #381 findings 1 to 3). PR #376 needs no item: its info finding (rows after the first 1,000 are dropped without notice until the frontend reads `truncated`) is in AIAD-438.
- Brief and label fixes from the PR #345 review: AIAD-442 is risk:high (finding 1) and uses the WCAG wording of AIAD-382 (finding 7). The AIAD-444 brief calls `.github/workflows/ci.yml` an always-check path, says that the Tech Lead pushes the branch, and adds `deploy/db-init/*.sh` to the shellcheck command (findings 2 and 6). AIAD-222 lists REQ-079 (finding 4). Findings 3 (AIAD-441, in flight) and 5 (AIAD-400, done) are not changed.
- `docs/api/openapi.yaml` parses as YAML again: the 200 description of `PUT /api/admin/connectors/{source}` is now a quoted scalar (no change of content).
- Folded into existing items: the EU-region command of the backup runbook goes to AIAD-222 (PR #329, finding 1).
- AIAD-328 is deleted: AIAD-441 replaces it, and its Vitest note goes to AIAD-342.
- The CI logs of the three failed runs also print "✘" for `frontend/e2e/screens/aiad-325.spec.ts:227`. That test has `test.fail()` (known gap, AIAD-339). It is an expected failure, not a flake: each run summary counts only `grid.spec.ts:81` as failed.
- Moved to `ready` by hand (brief exists, no open dependency): AIAD-213 (Tech Lead decision above), AIAD-433 (brief text fixed first), AIAD-441, AIAD-442 and AIAD-443.
- Planner fixes: the neutral `none` text in the AIAD-433 brief; REQ-066 and REQ-053 in the AIAD-437 brief; risk:high in the AIAD-382 brief; the AIAD-400 brief names every unstable injection case; REQ-095 says that "Pause sync" is one click and that "Confirm the cleanup" has a confirm step.
- Shared files: AIAD-442 is in the Data sources page line; AIAD-440 is in the Table widget line (with AIAD-436 and AIAD-438); AIAD-444 changes `.github/workflows/ci.yml` and merges as a batch of one.

## Asana and sign-in connections (main session, 2026-12-17)

The Tech Lead asked on 2026-12-16 and 2026-12-17 for Asana as a data source and for the easiest connection of each source. The design document is `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`. The Tech Lead approved it on 2026-12-17 ("start implementing the attached plan", main session, no orchestrator). This section is package 0 of that document (AIAD-511).

### Decisions

- The decisions D1 to D6 of the design document follow its recommendations (OQ-58). The Tech Lead's merge of the specification PR confirms this.
- Open: the priority of REQ-097 to REQ-100. Proposed: Should (OQ-59).
- The estimate rule splits each package of size L. The 12 build packages of the design document are 20 new items (AIAD-491 to AIAD-510) and two widened follow-ups of AIAD-384 (AIAD-468, AIAD-469).
- The items have no sprint label and no rank. The Tech Lead decides when each one starts. The order below is the dependency order.
- The provider values marked (C) in ADR-009 Amendment 2026-12-17 are confirmed by AIAD-503 (Asana), AIAD-505 (HubSpot) and AIAD-507 (Jira) with the registered apps, the revoke call and the replacement check included. AIAD-469 builds the revoke code for the provider table and needs no registered app of these three providers. A provider is not enabled before its task confirms its values. Exception: for Asana, the check follows the flag (ADR-009, note of 2026-12-17). The Tech Lead adds the confirmed values to the ADR.

### Items in dependency order

| Step | Key | Title (short) | Lane | Risk | Est. | Depends on | Package |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | [AIAD-511](tasks/AIAD-511.md) | Specification: requirements, ADR-009 amendment, design, tasks | docs | high | M | — | 0 |
| 1 | [AIAD-509](tasks/AIAD-509.md) | MOCO guided key | frontend | low | S | AIAD-511 | 10 |
| 1 | [AIAD-491](tasks/AIAD-491.md) | Shared OAuth module: provider table, token client, storage by source | backend | high | M | AIAD-511 | 1 |
| 1 | [AIAD-495](tasks/AIAD-495.md) | Asana connector: contract, field allow-list, access test | backend | high | M | AIAD-511 | 4 |
| 2 | [AIAD-492](tasks/AIAD-492.md) | Shared OAuth module: routes for each provider, PKCE | backend | high | M | AIAD-491 | 1 |
| 2 | [AIAD-493](tasks/AIAD-493.md) | Refresh before expiry and more than one time in a run | backend | high | M | AIAD-491 | 2 |
| 2 | [AIAD-496](tasks/AIAD-496.md) | Asana backfill and incremental sync | backend | high | M | AIAD-495 | 4 |
| 3 | [AIAD-468](tasks/AIAD-468.md) | Refresh in the connection test, the dialog lists and the live lookup | backend | high | M | AIAD-493 | 2 |
| 3 | [AIAD-494](tasks/AIAD-494.md) | "Connect with <provider>" in step 1 | frontend | high | S | AIAD-492 | 3 |
| 3 | [AIAD-497](tasks/AIAD-497.md) | Asana in the Admin API | backend | high | M | AIAD-495, AIAD-496 | 4 |
| 3 | [AIAD-498](tasks/AIAD-498.md) | Asana projects in `core.project`, link suggestions, reconciliation, synthetic data | backend | high | M | AIAD-496 | 5 |
| 4 | [AIAD-499](tasks/AIAD-499.md) | Asana workspace and project choice (step 3) | frontend | medium | M | AIAD-497 | 6 |
| 4 | [AIAD-469](tasks/AIAD-469.md) | Revocation for each provider | backend | high | M | AIAD-468, AIAD-491, AIAD-492 | 11 |
| 5 | [AIAD-500](tasks/AIAD-500.md) | Asana card, connect with a token, Manage, mapping name | frontend | medium | M | AIAD-497, AIAD-499 | 6 |
| 6 | [AIAD-503](tasks/AIAD-503.md) | Asana OAuth | backend, frontend | high | S | AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-494, AIAD-500, AIAD-502 | 7 |
| 6 | [AIAD-505](tasks/AIAD-505.md) | HubSpot OAuth | backend, frontend | high | M | AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-494, AIAD-504 | 8 |
| 6 | [AIAD-507](tasks/AIAD-507.md) | Jira OAuth: site, cloud ID, API gateway | backend | high | M | AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-506 | 9 |
| 7 | [AIAD-508](tasks/AIAD-508.md) | Jira OAuth in the dialog: site choice and texts | frontend | high | S | AIAD-507, AIAD-494 | 9 |
| 8 | [AIAD-510](tasks/AIAD-510.md) | Documents | docs | low | S | the build tasks | 12 |

Two lines can run at the same time after step 0: the OAuth line (AIAD-491 → AIAD-492, AIAD-493 → AIAD-468, AIAD-494) and the Asana line (AIAD-495 → AIAD-496 → AIAD-497, AIAD-498 → AIAD-499 → AIAD-500). They share `backend/src/aiad/sync/http.py`, `backend/src/aiad/sync/factories.py` and `backend/src/aiad/admin/connectors.py`, so one backend task of each line is open at a time. The Asana line ends with a source that works with a pasted token. AIAD-503 then adds the sign-in.

### External items (Tech Lead and IT Operations)

| Key | Action | Needed before |
| --- | --- | --- |
| [AIAD-501](tasks/AIAD-501.md) | An Asana test workspace, connected on Dev | The check of the Asana line with the real API (after AIAD-500) |
| [AIAD-502](tasks/AIAD-502.md) | Register the Asana app; three settings in each environment | AIAD-503 |
| [AIAD-504](tasks/AIAD-504.md) | Register the HubSpot app (private distribution); three settings in each environment | AIAD-505 |
| [AIAD-506](tasks/AIAD-506.md) | Register the Atlassian OAuth 2.0 (3LO) app; three settings in each environment | AIAD-507 |

The Tech Lead also adds the dated PRD note for Asana and the sign-in connections (`docs/prd.md`, as for OQ-56), and can ask MOCO if OAuth for the REST API is planned (REQ-100 notes).

### Risks

- A provider value marked (C) can differ from the documentation. Each provider task checks its values with the registered app before the code relies on them.
- The shared module replaces the Notion OAuth code. The Notion tests of AIAD-384 must pass without a change in their expectations (AIAD-491, AIAD-492).
- Asana tasks must not change the Jira figures. AIAD-498 has a test that compares the figures before and after an Asana import.
- Only Dev exists. The redirect URLs and the settings of Staging and Production follow when these environments exist.
