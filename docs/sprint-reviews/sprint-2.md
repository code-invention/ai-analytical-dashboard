# Sprint 2 review
<!-- Written by /sprint-review to docs/sprint-reviews/sprint-2.md. Goal: the Tech Lead can still explain the codebase without reading every PR. -->

**Period:** 2026-12-01 → 2026-12-09 · **Merged PRs:** 172 · **Items done:** 129 sprint-2 items (all agent tasks; 3 external items open) · **Token spend this sprint:** ≈84.6M tokens of the 120M Sprint 2 cap, about 70.5% (measured from the session logs on 2026-12-09 at 09:58 UTC, with this review so far; basis: uncached input + cache writes + output)

The period starts after the last PR of the Sprint 1 review (#132, 2026-12-01 12:13 UTC). It ends with the PR that closed sprint 2 in the tracker (#321, 2026-12-09 09:34 UTC). The first PR of the period is the Sprint 1 review itself (#133).

Open sprint-2 items, all external: AIAD-188 (Tech Lead: decide on the Claude and GitHub sources), AIAD-327 (Dev data: connectors on, first backfill, data-status check) and AIAD-380 (register the Notion public integration). AIAD-141 (curated revenue and margin) is parked behind AIAD-265 and has no sprint label. Its draft PR #117 stays open (Tech Lead, 2026-12-09).

## Sprint 2 in short

- **AI agent and chat:** the `api` holds a LangGraph agent with a guard, a tool loop and a 30 s deadline. Its tools are `get_metric`, `run_curated_sql` (database role `aiad_ai`, read-only), `search_knowledge`, `resolve_entity`, live lookups for the four sources and `propose_widget`. The chat API streams answers over SSE and keeps sessions per user and tenant. The chat page shows Markdown answers, sources and widget previews.
- **AI controls:** prompt-injection hardening (data blocks, prompt rules, tool allowlist, sensitive-SQL refusal), monthly token and cost caps per tenant, an append-only audit log, and one thread lock per conversation. An AI widget is applied only after a human approves it. The worker resumes the paused turn through the job queue (`agent.resume`).
- **Evaluation:** `aiad eval` grades 54 synthetic cases. The deploy script runs a sample of them after each Dev deploy, and a failed evaluation fails the deploy.
- **Dashboards:** dashboards and widgets (create, grid with drag and keyboard, filters, view-only sharing, copy). Two standard dashboards exist: Management Overview, and Capacity and Delivery. The worker creates them after the first successful import of a tenant.
- **Client 360:** a clients list, the Client 360 API and page, links to the source records, and the TeamOS projects of a client with start date, links, overview, success criteria, business value and the team table (without the contact email).
- **Sync:** the outbox dispatcher and the TeamOS index run on real syncs. TeamOS and Jira records go from `raw` into `core`. The HubSpot connector runs, but its records stay in `raw` (AIAD-289 is open). A nightly reconcile removes records that left the source. A guard stops a reconcile that would delete too much, and an Admin confirms or rejects it.
- **Data sources page (new scope, REQ-087 to REQ-097):** an Admin connects a source in the app. The API tests the access before it saves it, tests each entity type, lists the Notion databases, starts the first import now or after business hours, and shows the import result with a Review clients step. OAuth is decided (ADR-009 amendment) but not built.
- **Mapping:** link suggestions, AIAD registry clients and projects, a manual link, and the client mapping screen.
- **UI:** design tokens, the app shell, shared components and restyled pages from the Code Invention design boards. axe-core runs on every route in CI.
- **Database:** 25 Alembic migrations (0021 to 0045).
- **Process:** agents merge PRs of every risk label after the merge checklist (ADR-014 amendments). Tech Lead merge paths stay with the Tech Lead. Batches merge through merge trains. CI scans the images with Grype. Dev deploys only after CI is green on the same commit.
- **Not built yet:** uploads and datasets, webhooks, the audit log screen, drill-down and export, at-risk flags, alerts, retention jobs, backups, source OAuth, pause, resume and remove access, the Claude and GitHub sources, and the revenue and margin views (AIAD-141).

## What changed and why
| PR | Item | Requirement IDs | What changed | Why | Risk |
| --- | --- | --- | --- | --- | --- |
| #133 | — | — | Sprint 1 review and the Sprint 1 metrics rows | Sprint review | low |
| #134 | AIAD-273 | REQ-007, REQ-008, REQ-075, REQ-086 | A sync run that yields no final page now finishes and clears its cursor | AIAD-270 review finding: a stale cursor stopped later runs | medium |
| #137 | AIAD-156 | REQ-013, REQ-036, REQ-075 | Sync status and data freshness: API and display | Users see how fresh the data is | low |
| #135 | AIAD-151 | REQ-054, REQ-066 | RLS policies for the inactive employee, team lead and client roles (0021), proven inactive | Later roles of REQ-054 | high |
| #139 | — | none (process) | Design system reference in `project.yaml`, the agents and the skills | Tech Lead request 2026-12-01: every UI task uses the Code Invention design | medium |
| #141 | AIAD-280 | REQ-013, REQ-075 | Freshness uses the last finished run; the red `development` test is fixed | Findings of the #137 review that stayed open | low |
| #140 | AIAD-272 | REQ-001, REQ-058, REQ-063 | A failed sync run row when the connector setup fails | A setup failure left no run row | medium |
| #138 | AIAD-274 | REQ-004, REQ-005, REQ-016, REQ-017, REQ-021 | TeamOS records go from `raw` into `core` after each sync page (part A) | TeamOS records stopped in `raw` (AIAD-270 gap) | high |
| #143 | AIAD-279 | — (plan) | Plan item AIAD-279 for the design tokens | The frontend had no token theme | low |
| #144 | AIAD-283 | none (build fix) | mypy fix in the TeamOS test (`run_backfill`, `open_connector`) | #138 and #140 together broke `development` | low |
| #136 | AIAD-153 | REQ-006, REQ-077 | HubSpot connector: companies, deals, owners, deal-company links (into `raw`) | HubSpot source | high |
| #145 | AIAD-286 | none (CI) | Frontend CI runs in the Playwright image; browsers cached in `e2e-stack` | An Ubuntu mirror outage failed the Playwright installs | medium |
| #142 | AIAD-158 | REQ-022, REQ-066 | Hybrid knowledge search (vector and full text) on `v_knowledge_chunk` (0022) | Knowledge search for the agent | high |
| #146 | AIAD-276 | REQ-011, REQ-021, REQ-057, REQ-077 | Outbox dispatcher and `index.update` wired: TeamOS pages are indexed from real syncs | The index never ran on real data (Sprint 1 review) | high |
| #148 | AIAD-152 | REQ-019, REQ-029, REQ-031 | Curated `agg_issue_daily`, `v_pipeline`, `v_delivery_health` (0023) | Data for the Overview and Capacity dashboards | high |
| #149 | AIAD-271 | REQ-001, REQ-010 | Connector config keys match the OpenAPI body | One documented config shape | medium |
| #147 | AIAD-279 | REQ-076 | Design tokens: theme module, fonts, token colours | Base for every UI task | low |
| #150 | AIAD-284 | none (CI) | `deploy-dev` runs only after `ci` succeeded on the same commit | A commit with red CI deployed to Dev on 2026-12-01 | high |
| #152 | AIAD-278, 281, 282, 287 | — (plan) | Briefs for AIAD-278, 281, 282 and 287 | Unblock `promote`; carry the lessons of #136 and #138 | low |
| #153 | AIAD-155 | REQ-001, REQ-010 | Connector config API with Jira project selection and sync filters | An Admin sets what to sync | medium |
| #154 | AIAD-154 | REQ-009, REQ-010, REQ-057, REQ-075 | Nightly reconcile of deleted, deselected and excluded records | Remove records that left the source or the scope | high |
| #155 | AIAD-159 | REQ-016, REQ-040, REQ-066 | LangGraph checkpointer tables in schema `agent`, owned by Alembic, with RLS (0024) | PR #5 review finding 4: chat state per tenant and user | high |
| #151 | AIAD-285 | none (process) | Merge rule: the PR head must contain `development` before a squash merge | #138 and #140 were each green, but together they broke `development` | medium |
| #157 | AIAD-186 | REQ-003, REQ-004, REQ-005, REQ-006, REQ-070, REQ-077 | Never-store scan and PII inventory check (tests only) | Prove that excluded fields are not stored | medium |
| #163 | AIAD-287 | none (CI) | Documents the `deploy-dev` late-entry case and the manual re-run | #150 review finding | low |
| #156 | AIAD-160 | REQ-055, REQ-082 | Append-only audit log `app.audit_event` (0025) and the agent audit callback | Audit of AI activity | high |
| #159 | AIAD-178 | REQ-024, REQ-026, REQ-033 | Dashboards and widgets CRUD with layout save, view-only sharing and copy (0026) | Personal dashboards | high |
| #164 | AIAD-161 | REQ-035, REQ-036, REQ-040, REQ-072 | LangGraph agent graph: guard, ReAct loop, 30 s deadline | Core of the AI agent (ADR-006) | medium |
| #160 | AIAD-282 | REQ-006, REQ-007, REQ-070 | HubSpot connector registered in the worker factories | Every HubSpot job failed with `UnknownSourceError` | high |
| #162 | AIAD-278 | none (CI) | Grype scan of the web and api images; the deploy fails on CRITICAL | No deploy of an image with a known critical CVE | high |
| #158 | AIAD-157 | REQ-017 | Client and project link suggestions with confirm and reject APIs (0027) | Link records across sources | high |
| #166 | AIAD-179 | REQ-026, REQ-076 | Dashboard grid with drag, resize and keyboard controls | Arrange widgets | low |
| #168 | AIAD-163 | REQ-019, REQ-036, REQ-037 | `get_metric` agent tool with definition version and freshness | The agent answers from approved metrics | high |
| #161 | AIAD-281 | REQ-004, REQ-016, REQ-075, REQ-077 | Jira records go from `raw` into `core` after each sync page | Delivery-health aggregates get Jira data | high |
| #165 | AIAD-247 | REQ-070, REQ-077 | Request ID on audit entries | Trace a job's audit entry to its request | high |
| #170 | AIAD-164 | REQ-037, REQ-066, REQ-067 | `run_curated_sql` tool: sqlglot check, role `aiad_ai`, read-only, timeout, row cap | Safe ad-hoc SQL for the agent (PR #5 finding 3) | high |
| #172 | AIAD-175 | REQ-040, REQ-042 | `propose_widget` tool with interrupt | The AI proposes a widget; a human approves it | medium |
| #169 | AIAD-162 | REQ-035, REQ-036, REQ-040, REQ-072 | Chat session endpoints and the SSE message stream (0028) | Chat API | high |
| #174 | AIAD-292 | none (image) | Critical CVEs cleared in the web and api images | The new Grype gate found them | high |
| #173 | AIAD-169 | REQ-060, REQ-081 | Monthly AI token and cost caps per tenant in the guard; caps API (0029) | Limit AI spend | high |
| #176 | AIAD-293 | none (process) | Merge train process for PR batches | 8 approved PRs merged one at a time on 2026-12-02 | high |
| #167 | AIAD-166 | REQ-039, REQ-040, REQ-069 | Live lookup tools for Jira and TeamOS; results dropped from the saved state | Fresh details without storing them | high |
| #180 | AIAD-291 | REQ-017 | AIAD registry clients and projects through the mapping API (0030) | #158 review finding 1; Tech Lead option (a) | high |
| #178 | AIAD-170 | REQ-035, REQ-040, REQ-072, REQ-076 | Chat panel with streamed answers, sessions and inline widgets | Chat UI | low |
| #179 | AIAD-180 | REQ-033, REQ-049 | Dashboard list, create, add-widget and share screens | Dashboard UI | low |
| #184 | — | — | Dependabot: backend uv group (4 updates) | Dependency upkeep | — |
| #183 | — | — | Dependabot: frontend npm group (8 updates) | Dependency upkeep | — |
| #182 | — | — | Dependabot: GitHub Actions group (2 updates) | Dependency upkeep | — |
| #181 | AIAD-294 | none (process) | Agents merge PRs of every risk label after the merge checklist (ADR-014 amendment) | The Tech Lead no longer merges each `risk:high` PR | high |
| #189 | AIAD-298 to 300 | — (plan) | Follow-up tasks AIAD-298 to 300 | Review findings of #186 and #187 | low |
| #186 | AIAD-181 | REQ-027 | Global date range and client filters | Filter dashboards | low |
| #185 | AIAD-297 | none (process) | The merge checklist closes the `@claude` mention-run gap | A mention run could post a forged review | high |
| #188 | AIAD-165 | REQ-022, REQ-038, REQ-069 | `search_knowledge` and `resolve_entity` tools with data blocks; `v_entity_name` (0031) | The agent finds pages and entities | high |
| #187 | AIAD-171 | REQ-036, REQ-049 | Sources under each chat answer | Show where an answer comes from | low |
| #190 | AIAD-184 | REQ-029, REQ-071 | Prebuilt Management Overview dashboard | First standard dashboard | high |
| #191 | AIAD-182 | REQ-017, REQ-030, REQ-053 | `GET /api/clients` and `GET /api/clients/{id}/360`; Client 360 views (0032) | Client 360 API | high |
| #193 | AIAD-167 | REQ-039 | Live lookup tools for MOCO and HubSpot | Fresh details without storing them | high |
| #195 | AIAD-183 | REQ-030, REQ-071, REQ-076 | Client 360 page | Client 360 UI | low |
| #192 | AIAD-168 | REQ-069 | Prompt-injection hardening of the agent (data blocks, prompt rules, tool allowlist) | Planted text in a source must not control the AI | high |
| #196 | AIAD-301, 304 | — (plan) | Plan for the agent composition root and the credential path | Chat answered 503 on Dev: nothing composed the agent | low |
| #197 | AIAD-301 | REQ-035, REQ-060 | The API lifespan composes the AI agent (part 1 of 2) | Every chat turn returned 503 | high |
| #198 | AIAD-304 | REQ-035, REQ-039, REQ-040, REQ-060, REQ-070 | Agent source credential function (0033, SECURITY DEFINER) and connector opener | A Management user cannot read the credential that a live lookup needs | high |
| #199 | AIAD-306 | none (process) | Agents merge on APPROVE without a Tech Lead comment; Tech Lead merge paths | Tech Lead decision 2026-12-03 | high |
| #200 | AIAD-307 | none (process) | `scripts/` becomes a Tech Lead merge path | #199 review finding 1 | high |
| #194 | AIAD-172 | REQ-041, REQ-072, REQ-080 | `aiad eval` CLI, grading, `app.eval_case` and `app.eval_run` (0034) | AI evaluation on deploy (ADR-013) | high |
| #202 | AIAD-298 | REQ-036 | The sources event carries metric, version and draft flag | `sources.metrics` was always empty | medium |
| #201 | AIAD-173 | REQ-035, REQ-036, REQ-037, REQ-038, REQ-069, REQ-080 | Synthetic evaluation set of 51 cases | Cases for the eval gate | low |
| #204 | AIAD-302 | REQ-035, REQ-042, REQ-043 | The chat sends the dashboard ID; `propose_widget` is on for dashboard chats | The proposal event was never emitted | high |
| #205 | AIAD-303, 305, 174 | — (plan) | Briefs for AIAD-303 and 305; AIAD-174 extended | `promote` needs briefs; the Dev eval was skipped | low |
| #203 | AIAD-176 | REQ-043, REQ-055, REQ-067 | Approvals API: an AI widget is applied only after a matching approval (0035) | Human approval of AI widgets | high |
| #206 | AIAD-309 to 311 | — (plan) | Approval resume items AIAD-309 to 311 | Tech Lead split of #203 | low |
| #208 | AIAD-310 | — (plan) | AIAD-310 without the owner password | Tech Lead decision: `aiad_owner` stays migrations-only | low |
| #209 | AIAD-313 to 327 | — (plan) | UI tasks from the design boards and real data on Dev (AIAD-313 to 327) | Tech Lead 2026-12-04: the pages look like wireframes | low |
| #207 | AIAD-309, 312 | none (decisions) | ADR-003 and ADR-006 amendments: queued approval resume; the worker uses `aiad_app` for it | Design of the resume after the #203 and #206 reviews | high |
| #211 | AIAD-315 | REQ-013, REQ-058, REQ-078 | Data status per tenant and connector in the deploy summary; `aiad data-status` | Dev is VPN-only: agents see the data state only in the deploy summary | high |
| #213 | AIAD-313 | REQ-013, REQ-076, REQ-083 | App shell with sidebar, top bar, breadcrumbs and account menu | Design boards 04, 07 and 08 | medium |
| #212 | AIAD-314 | REQ-076 | Shared UI components from the design system | Pages built their own boxes and states | low |
| #210 | AIAD-316 | REQ-005, REQ-030, REQ-057 | TeamOS clients come from the project rows | The real TeamOS has no clients database, so `core.client` was empty | high |
| #216 | AIAD-327 | — (plan) | AIAD-327 steps use the API source name `teamos` and the migrate container | Correct the Dev data steps | low |
| #217 | AIAD-333 | — (plan) | Plan: settings checks outside dev | The migrate CLI and the worker failed without the api secrets | low |
| #215 | AIAD-332 | — (plan) | Plan: person name lookup in `resolve_entity` | The chat could not answer "hours of <name>" | low |
| #219 | AIAD-333 | REQ-013, REQ-058, REQ-062, REQ-066, REQ-068, REQ-070 | The app DB password and the session secret are checked where they are used | The migrate CLI and the worker failed on the settings check outside dev | high |
| #218 | — | — (plan) | Tech Lead answers to plan §13; board screenshots in `docs/design/boards/` | UI PRs compare against the boards | low |
| #220 | AIAD-317 | REQ-033, REQ-076 | Dashboards list page restyled | Wireframe look | low |
| #222 | AIAD-319 | REQ-019, REQ-020, REQ-076 | Metrics catalog table with status badges and detail card | Wireframe look | low |
| #223 | AIAD-320 | REQ-035, REQ-076 | Chat page restyled from the AI application board | Wireframe look | low |
| #224 | — | — (plan) | Tech Lead decisions: HubSpot hide rule and at-risk thresholds | Record decisions of 2026-12-04 | low |
| #221 | AIAD-318 | REQ-030, REQ-076 | Client 360 restyled as dashboard template A | Wireframe look | low |
| #230 | AIAD-324 | REQ-035, REQ-036, REQ-069, REQ-076 | Chat answers render as safe Markdown with source chips | Readable answers; model output must not inject HTML | medium |
| #227 | AIAD-321 | REQ-030, REQ-076 | Clients list page and sidebar item | Client 360 had no entry point | low |
| #228 | AIAD-322 | REQ-026, REQ-027, REQ-033, REQ-076 | Dashboard detail page restyled | Wireframe look | low |
| #229 | AIAD-323 | REQ-024, REQ-034, REQ-076 | Widgets restyled: stat card, quiet charts, table, states | Wireframe look | low |
| #232 | AIAD-327 | — (plan) | Second data-status read recorded on AIAD-327 | The read was still before the backfill | low |
| #226 | AIAD-309, 334 | — (plan) | Brief for the AIAD-309 resume handler; new item AIAD-334 | Plan the approval resume | low |
| #233 | AIAD-335 to 338 | — (plan) | Resume decisions recorded; follow-up tasks AIAD-335 to 338 | Tech Lead answers of 2026-12-04 | low |
| #234 | AIAD-334 | none (decisions) | ADR-006 amendment names AIAD-334 for the thread lock | ADR and backlog named different tasks (#226 check) | low |
| #235 | AIAD-334 | REQ-035, REQ-060, REQ-081 | Agent thread lock and per-model-call cap hook | One turn per thread; the cap is checked on each model call | medium |
| #236 | AIAD-336 | REQ-049, REQ-069 | Markdown images are blocked in chat answers | An image URL can leak data after a prompt injection | medium |
| #238 | AIAD-337 | REQ-026, REQ-076 | Flaky grid E2E drags fixed | CI failed at random | low |
| #237 | AIAD-335 | REQ-024, REQ-026, REQ-029, REQ-033, REQ-076 | Jira and HubSpot widgets are hidden unless the connector is enabled | Tech Lead hide rule of 2026-12-04 | low |
| #241 | AIAD-326 | REQ-013, REQ-076, REQ-083 | Home page with start cards, freshness and recent lists | Landing page from the boards | low |
| #242 | AIAD-338 | REQ-024, REQ-033, REQ-076 | Widget loading, error with Retry and not-connected states | Review findings on #228 and #229 | low |
| #244 | AIAD-303 | REQ-055 | Refused agent tool calls are audited | #192 review finding 4 | medium |
| #243 | AIAD-325 | REQ-029, REQ-071, REQ-076 | Management Overview laid out like dashboard template A | Match the board | low |
| #245 | AIAD-340 (the title says 339) | REQ-035 | Flaky thread lock waiter test fixed | CI failed at random on #243 and #244 | low |
| #246 | AIAD-174 | REQ-041, REQ-072, REQ-080 | The deploy script runs the eval; the cases ship in the api image | The Dev eval was skipped: the image had no cases | high |
| #240 | AIAD-332 | REQ-037, REQ-038, REQ-053, REQ-054, REQ-066, REQ-069, REQ-077, REQ-078 | `resolve_entity` maps a person name to the person ID (0036) | The chat could not answer "hours of <name>" | high |
| #251 | AIAD-305 | REQ-030 | Client 360 source records link to the source systems | #195 review: REQ-030 asks for links | medium |
| #252 | AIAD-185 | REQ-031, REQ-071 | Capacity and Delivery dashboard | Second standard dashboard | high |
| #247 | — | none (budget) | Sprint 2 token cap 80M, pause 64M | Spend near the 48M pause with tasks left | low |
| #248 | AIAD-309 | none (decisions) | ADR-006 amendment: one widget proposal per agent turn | LangGraph holds one pending interrupt only | medium |
| #249 | — | none (process) | The reviewer agent prints the full `Reviewed head` SHA | Merge checklist condition 1 needs the full SHA | low |
| #253 | AIAD-177 | REQ-042, REQ-043, REQ-076 | AI widget previews in the chat with approve and reject | Approval UI | low |
| #254 | AIAD-309 | REQ-039, REQ-042, REQ-043, REQ-060, REQ-066, REQ-067, REQ-072, REQ-077 | A second widget proposal in one turn is refused (PR 1 of 2) | ADR-006 amendment 2026-12-07 | high |
| #256 | AIAD-187 | REQ-076, REQ-083 | axe-core on every route; the a11y suite runs on Chromium and Firefox in CI | REQ-076: no serious axe violation on any page | high |
| #258 | AIAD-299 | REQ-036, REQ-040 | Sources of an answer reopened from the chat history | A reopened answer showed no sources | high |
| #250 | AIAD-342 to 350 | — (plan) | Planning follow-ups of 2026-12-07 (AIAD-342 to 350) | Flaky Vitest, Dev eval bugs, eval service, seed runbook, answer language | low |
| #255 | AIAD-309 | REQ-039, REQ-042, REQ-043, REQ-060, REQ-066, REQ-067, REQ-072, REQ-077 | Approval resume job handler (PR 2 of 2) | Resume the paused turn after a decision, in the worker | high |
| #259 | AIAD-300 | REQ-027, REQ-076 | Accessible client select in the dashboard filter bar | #186 review finding | low |
| #262 | — | none (CI) | The CI review prompt requires the full `Reviewed head` SHA | CI reviews printed a short SHA | low |
| #261 | AIAD-312 | REQ-012, REQ-035, REQ-043, REQ-055, REQ-060, REQ-067, REQ-068, REQ-072, REQ-081 | Approval resume job wired: enqueue, worker registration, deploy environment | The handler of #255 ran nowhere | high |
| #263 | AIAD-351 to 354 | — (plan) | Tech Lead decisions of 2026-12-07; plan AIAD-351 to 354 | Mass-delete guard for the reconcile | low |
| #260 | AIAD-341 | REQ-055, REQ-072 | The resume job is tested through `process()` | Tests split from AIAD-309 | high |
| #266 | — | none (budget) | Sprint 2 pause 64M → 78M | The data-sources plan needs ≈76M | low |
| #257 | AIAD-343 | REQ-041, REQ-069, REQ-080 | Eval injection cases fixed: majority-of-3 judge, prompt rule, rubrics | The Dev eval scored 8/10, so every Dev deploy was red | high |
| #265 | AIAD-363, AIAD-367 to 394 | REQ-087 to REQ-097 (new) | Data sources page plan: REQ-087 to REQ-097, design section §5.2, 28 tasks, sprint 2 re-plan | Tech Lead 2026-12-07: connector setup in the app for non-technical Admins | low |
| #264 | AIAD-346 | REQ-035, REQ-083 | Explicit answer language rule; language check in the eval set | Answers came in the wrong language | medium |
| #270 | AIAD-351 | REQ-009, REQ-010, REQ-057, REQ-058, REQ-077 | A reconcile stops when it would delete too much of a source | A wrong config could delete the records of a source | high |
| #267 | AIAD-349 | REQ-005, REQ-010, REQ-091 | TeamOS database IDs are validated and checked in the connection test | A wrong ID could make a reconcile delete TeamOS records | medium |
| #269 | AIAD-369 | REQ-076, REQ-089 | Dialog, stepper and toast components | Needed by the connect dialog | low |
| #268 | AIAD-348 | REQ-030 | Clients empty state copy by role | The text was wrong for a Management user | low |
| #273 | AIAD-367 | REQ-002, REQ-055, REQ-070 | Connector changes are recorded as `admin_change` audit rows (0037) | Audit of Admin actions on data sources | high |
| #274 | AIAD-379 | REQ-002, REQ-068, REQ-096, REQ-097 | ADR-009 amendment: Notion OAuth tokens, refresh, state and data flow | Decision before the OAuth build (AIAD-384, 385) | high |
| #272 | AIAD-375 | REQ-017, REQ-053, REQ-093 | Review clients API with look-alike groups | Create AIAD clients from source records without duplicates | high |
| #275 | AIAD-368 | REQ-002, REQ-067, REQ-070, REQ-090 | Access test per entity type of a source, with an explanation | An Admin sees what the access can read | medium |
| #278 | AIAD-352 | REQ-002, REQ-009, REQ-010, REQ-058, REQ-095 | An Admin reviews and confirms a stopped reconcile | Release path of the mass-delete guard | high |
| #277 | — | none (budget) | Sprint 2 limits +30M (cap 110M, pause 108M, cut line 106M) | Keep all planned tasks in sprint 2 | low |
| #276 | AIAD-396 to 399 | — (plan) | Plan: TeamOS projects on Client 360 (AIAD-396 to 399) | The TeamOS card was empty for a linked client | low |
| #279 | AIAD-400 | — (plan) | Bug item AIAD-400 (flaky injection eval); #276 review notes | One Dev eval run scored 9/10 | low |
| #280 | AIAD-372 | REQ-002, REQ-007, REQ-011, REQ-012, REQ-092 | The first import starts now or after business hours, with audit (0038) | An Admin chooses when the 24-month import runs | high |
| #282 | AIAD-401 | — (plan) | Bug item AIAD-401 (start-now retry); #279 review notes | #280 review finding | low |
| #281 | AIAD-396 | REQ-005, REQ-030, REQ-077 | Client 360 lists every TeamOS project of a client (0039) | The card was empty for a linked client | high |
| #283 | AIAD-201 | REQ-007, REQ-013, REQ-053, REQ-058, REQ-088 | Data sources overview API: status, counts, first import, run history (0040) | Data for the Data sources page | high |
| #285 | AIAD-191, AIAD-402 to 406 | — (plan) | AIAD-191 split; follow-ups AIAD-402 to 406 | Plan the client mapping screen in parts | low |
| #286 | AIAD-370 | REQ-002, REQ-068, REQ-070, REQ-089, REQ-090 | The connect API tests the unsaved access and saves it only after a pass | No broken access is stored | high |
| #284 | AIAD-191 | REQ-017, REQ-076 | Client link suggestions screen with confirm and reject (part 1 of 2) | Mapping UI | low |
| #287 | AIAD-407, 408, 397 to 399 | — (plan) | AIAD-407 filed; AIAD-397 to 399 moved to sprint 2; Client 360 Projects section (AIAD-408) | Tech Lead 2026-12-08: full TeamOS project details in sprint 2 | low |
| #288 | AIAD-371 | REQ-005, REQ-057, REQ-067, REQ-091 | Lists the Notion databases and resolves a pasted link | An Admin picks the TeamOS database without an ID | medium |
| #289 | AIAD-202 | REQ-053, REQ-058, REQ-076, REQ-087, REQ-088 | Data sources page with one card per source | Admin UI for the sources | medium |
| #290 | AIAD-407 | REQ-041, REQ-077 | The eval log shows the provider error type and the HTTP status | A Dev eval of 0/10 hid a spent provider quota (429) | low |
| #291 | AIAD-403 | REQ-058, REQ-077, REQ-088, REQ-090 | A 401 or 403 is stored as `SourceAccessRejected` and shown as `access_rejected` | #283 review follow-up | medium |
| #292 | AIAD-408 | REQ-030, REQ-076 | Client 360 Projects section and TeamOS summary card | Room for the project details | low |
| #293 | AIAD-377 | REQ-029, REQ-031, REQ-052, REQ-094 | Standard dashboards are created automatically after the first successful import (0041) | Tech Lead decision 2026-12-07 (Q5 a) | high |
| #294 | AIAD-409 to 416 | — (plan) | Follow-up items AIAD-409 to 416 | Review findings of #286, #288, #289 and #291 | low |
| #298 | — | none (budget) | Sprint 2 limits +10M (cap 120M, pause 118M, cut line 116M) | Merge the last 14 tasks without a pause | low |
| #297 | AIAD-410 | REQ-076, REQ-087, REQ-088 | Admin-only no-access text; correct record names on Data sources | #289 review findings 1 and 2 | low |
| #300 | AIAD-409 | REQ-090, REQ-091 | `access_rejected` when Notion rejects the saved TeamOS token on a link | #288 review finding | low |
| #296 | AIAD-411 | REQ-070, REQ-089, REQ-090 | The pasted secret is trimmed before the connect test and the store | A key with a trailing space failed as `access_rejected` | high |
| #299 | AIAD-404 | REQ-017 | Manual link of an unlinked source record to a registry client or project (0042) | A link came only from an AI suggestion | high |
| #304 | AIAD-376 | REQ-030, REQ-076, REQ-093 | Import result line and Review clients page on Data sources | UI for #272 | medium |
| #302 | AIAD-402 | REQ-017, REQ-076 | AIAD clients table and create client on the client mapping screen | Part 2 of the AIAD-191 split | low |
| #307 | AIAD-397 | REQ-005, REQ-030, REQ-076, REQ-077 | TeamOS project start date and links are synced and shown on Client 360 (0043) | Tech Lead 2026-12-08: full project details | high |
| #308 | AIAD-373 | REQ-002, REQ-076, REQ-089, REQ-090 | Connect dialog with access and test steps (replaces #303) | UI for the connect API | high |
| #311 | AIAD-398 | REQ-005, REQ-030, REQ-076, REQ-077 | Overview, success criteria and business value per TeamOS project are stored and shown (0044) | Tech Lead 2026-12-08: full project details | high |
| #305 | AIAD-378 | REQ-076, REQ-094 | Standard dashboards state with Try again on the Data sources page | UI for #293 | low |
| #309 | AIAD-406 | REQ-017, REQ-076 | Rename and delete dialogs for an AIAD client on the client mapping screen | Mapping UI | low |
| #315 | AIAD-374 | REQ-010, REQ-076, REQ-086, REQ-091, REQ-092 | The connect dialog lets the Admin choose what to sync and start the first import | Last steps of the connect flow | medium |
| #313 | AIAD-405 | REQ-017, REQ-076 | Link an unlinked record to a client on the client mapping screen | UI for #299 | low |
| #312 | AIAD-399 | REQ-005, REQ-030, REQ-076, REQ-077 | Team table per TeamOS project is stored and shown, without the contact email (0045) | Tech Lead 2026-12-08: keep all rows, never the contact email | high |
| #318 | AIAD-418 to 432 | — (plan) | Follow-up items AIAD-418 to 432 (sprint 3) | Review findings of the last batch | low |
| #320 | AIAD-433 | — (plan) | Item AIAD-433: standard dashboards gap for a tenant that imported before 2026-12-08 | Tech Lead question of 2026-12-09 | low |
| #321 | AIAD-141 | — (plan) | Sprint 2 closed without AIAD-141 | Tech Lead decision 2026-12-09 | low |

"—" in the Risk column: Dependabot PRs without a risk label. "— (plan)" in the Requirement IDs column: a planning or tracker PR; the requirement IDs are in the briefs that it adds. A number such as "(0031)" is the Alembic migration that the PR adds.

## Architecture now
```mermaid
flowchart LR
  classDef new fill:#e6f4ea,stroke:#2e7d32
  classDef off fill:#f5f5f5,stroke:#9e9e9e,stroke-dasharray:4 3
  BROWSER["Browser"] -- HTTPS --> WEB
  subgraph VM["EU VM, Docker Compose per environment (only Dev runs)"]
    WEB["web (nginx)<br/>React app: Home, Dashboards (grid, Overview, Capacity),<br/>Clients and Client 360, Chat, Metrics,<br/>Admin: Data sources, Review clients, Client mapping"]:::new
    API["api (FastAPI BFF)<br/>auth, me, metrics, query, freshness,<br/>dashboards and widgets, clients and Client 360,<br/>chat (SSE), approvals,<br/>admin: connectors, sync-runs, prebuilt-dashboards,<br/>link-suggestions, registry, people, ai-caps, excluded pages"]:::new
    AGENT["AI agent (LangGraph, inside api)<br/>guard and caps, tool loop, 30 s deadline<br/>get_metric, run_curated_sql (role aiad_ai),<br/>search_knowledge, resolve_entity,<br/>live lookups, propose_widget"]:::new
    WRK["worker<br/>sync: backfill, incremental, reconcile with delete guard<br/>outbox dispatcher and index.update<br/>link.suggest, people.match, aggregate.refresh,<br/>dashboards.seed, agent.resume (as aiad_app)"]:::new
    DB[("db: PostgreSQL 16 + pgvector<br/>raw · core · curated · app · agent, RLS<br/>migrations 0001 to 0045")]:::new
    DEP["deploy script<br/>pull, migrate, up, health check,<br/>evaluation, data status"]:::new
    LATER["Not built: uploads and datasets, webhooks,<br/>audit screen, drill-down and export, at-risk flags,<br/>alerts, retention jobs, source OAuth, pause and resume"]:::off
  end
  WEB -- "/api/*" --> API
  API --> AGENT
  API --> DB
  AGENT -- "checkpointer, curated views" --> DB
  WRK --> DB
  API -. "jobs in app.job: agent.resume, sync.backfill" .-> WRK
  API -- "OIDC code flow + PKCE" --> ENTRA["Entra ID"]
  WRK -- "GET only, rate budgets" --> MOCO["MOCO<br/>users, absences, time entries"]
  WRK -- "GET only" --> NOTION["TeamOS (Notion)<br/>projects, clients from project rows,<br/>project details, pages for the index"]:::new
  WRK -. "built, not connected for Code Invention" .-> JIRA["Jira"]:::new
  WRK -. "built, records stay in raw (AIAD-289)" .-> HS["HubSpot"]:::new
  API -- "access tests, Notion database list, live lookups" --> SRC["MOCO, Notion, Jira, HubSpot<br/>(GET only)"]:::new
  AGENT -- "chat" --> OAI["OpenAI EU endpoint<br/>(Azure OpenAI EU fallback)"]:::new
  WRK -- "embeddings, resumed turns" --> OAI
  CI["GitHub Actions<br/>ci, Grype image scan, deploy-dev"]:::new -- "SSH forced command" --> DEP
  DEP -. "aiad eval in the api container" .-> API
```
Green = built or changed in Sprint 2. Grey dashed = not built.

Changes since the Sprint 1 review:
- **Components:** the AI agent exists inside the `api` and, for the resume job, inside the `worker`. The outbox dispatcher and the TeamOS index handler run now (AIAD-276). The worker has new job kinds: `sync.reconcile`, `index.update`, `link.suggest`, `people.match`, `aggregate.refresh`, `dashboards.seed` and `agent.resume`. `agent.resume` uses a second database engine with the role `aiad_app` (ADR-003 amendment). The `web` app has an app shell and the pages Home, Dashboards, Clients, Client 360, Chat, Metrics, Data sources, Review clients and Client mapping.
- **Endpoints:** `/api/freshness`; `/api/dashboards` and `/api/widgets/{id}`; `/api/clients` and `/api/clients/{id}/360`; `/api/chat/sessions` with the SSE stream; `/api/approvals`. Under `/api/admin`: `ai-caps`; `connectors` (config, `connect`, `test`, `sync` with `startNow`, `first-import-window`, `reconcile/stopped`, `reconcile/confirm`, `jira/projects`, `teamos/databases`, `teamos/resolve-link`); `sync-runs`; `prebuilt-dashboards` with `retry`; `link-suggestions`; `registry` (list, unlinked records, Review clients, create, link, rename, delete).
- **Data model:** migrations 0021 to 0045. New tables: `agent` checkpointer tables, `app.audit_event`, dashboards, shares and widgets, `app.chat_session`, `app.ai_cap`, `app.eval_case`, `app.eval_run`, `app.widget_proposal`. New curated views: `v_knowledge_chunk`, `agg_issue_daily`, `v_pipeline`, `v_delivery_health`, `v_entity_name` (with person names), `v_client_360_*`. New columns on `core.project`: `start_date`, `links`, overview, success criteria, business value and `team`. New RLS policies for the inactive roles, and `app_requeue` on `app.job`.
- **Database functions (SECURITY DEFINER):** link suggestion admin functions (0027), registry admin functions (0030), `app.agent_source_credential` (0033), `core.admin_source_counts` (0040), `app.ensure_prebuilt_dashboard` and `app.prebuilt_dashboard_count` (0041), `core.admin_link_registry_record` (0042). All are granted to `aiad_app`, except `ensure_prebuilt_dashboard` (`aiad_worker`). They trust the session settings `app.tenant_id` and `app.roles`, as the RLS policies do.
- **Integrations:** all four connectors are registered in the worker. MOCO and TeamOS run on Dev. Jira is built but not connected for Code Invention. HubSpot writes to `raw` only. The agent and the Admin API call the sources live (GET only). Source credentials are API keys and tokens only.
- **Deploy and CI:** `deploy-dev` runs only after `ci` succeeded on the same commit. A Grype scan fails the run on a CRITICAL finding. The deploy script runs `aiad eval` in the `api` container and prints a data status per tenant and connector. The `api` container holds the worker database password for the evaluation run rows (AIAD-174).
- **CLI:** new commands `aiad seed-dashboards`, `aiad data-status` and `aiad eval`.

**Code vs `docs/architecture.md`:** the document was updated in many Sprint 2 PRs, but it mixes built parts and planned parts without a mark. These points do not match the code at `81cbe3c5`:
1. **§1.1 (line 26), open since the Sprint 1 review:** the context diagram labels the AI provider "OpenAI API (standard endpoint; EU endpoint or Azure OpenAI EU by configuration)". The EU endpoint is required in every environment (ADR-005 amendment).
2. **Header (lines 3 to 5):** it says "Status: proposed, for Gate 2", "REQ-001 to REQ-085" and "ADR-001 to ADR-013 (all `proposed`)". Gate 2 is approved, the requirements go to REQ-097, and there are 16 ADRs.
3. **Notion OAuth reads as built:** §3.1 (`kind` `oauth`, `app.oauth_state`), §3.3 (`app.store_refreshed_token()`, `app.purge_oauth_state()`), §4 (OAuth start and callback), §8, §9 and §12 (`NOTION_OAUTH_*`). No OAuth code, table or function exists for a source. Only §5.2 says that the build starts later (AIAD-384, AIAD-385, sprint 3).
4. **Pause, resume and remove access read as built:** §4 and §5.2 describe `POST …/pause`, `POST …/resume` and `DELETE …/credentials`. `backend/src/aiad/admin/connectors.py` has no such route, and the scheduler does not read `paused` (AIAD-381, sprint 3).
5. **Worker row in §2 and roles in §3.3:** the document gives the worker "audit and chat retention; failed-sync alerts; evaluation runs (CLI)". No retention job, alert job or `app.purge_audit()` exists. The evaluation runs in the `api` container (`deploy/deploy.sh`, `docker compose exec -T api aiad eval`). §3.3 says that only the worker uses `aiad_worker`, but `deploy/compose.yaml` gives the worker password to the `api` service too.
6. **Evaluation in §11 and §12:** the deployment diagram says "eval synthetic (50) + management set"; the deploy script runs the synthetic set only. §12 says "the image holds no cases until AIAD-173"; `backend/Dockerfile` copies the cases now.
7. **HubSpot in §3.1:** `core.company` and `deal` are listed as filled from HubSpot. `backend/src/aiad/sync/hooks.py` has mapping hooks for MOCO, Notion and Jira only (AIAD-289, backlog, no sprint).
8. **Outbox in §5:** "`link.suggest` adds its route with AIAD-157". The outbox has one route (TeamOS document → `index.update`). `link.suggest` is queued at the end of a sync run and from the registry API.
9. **§5.2:** the `admin_change` step type is from migration 0037, not 0025.
10. **Missing from the document:** the reconcile guard endpoints (`reconcile/stopped`, `reconcile/confirm`); `GET /api/admin/connectors/first-import-window`; the manual link (`POST /api/admin/registry/{type}/{id}/links`, `core.admin_link_registry_record`, 0042); the function names of 0041; the `run_after` grant of 0038 in §3.3; the TeamOS project start date (0043); the frontend routes `/admin/mapping/clients` and `/admin/data-sources/$source/review-clients`.
11. **Designed, not built, and not marked as such:** uploads and datasets, drill-down and export, at-risk projects and thresholds, margin target, AI usage, the audit screen, the onboarding checklist, webhooks, the `query_dataset` tool, and the views of AIAD-141 (revenue, margin, unbilled hours).

One Sprint 1 point is closed: the worker label in §1.2 ("connectors, index, outbox, agent resume") matches the code now.

Also open on a Tech Lead path: `project/decisions/adr-007-sync-job-queue-and-outbox.md` line 11 still names `test_connection()` in the connector contract. The code and the document say `check_access()` (review of #275).

**Request to the solution-architect:** update `docs/architecture.md` for points 1 to 10, and mark each part of point 11 as "planned" with its work item. An ADR change goes in its own PR for the Tech Lead.

## New ADRs
No new ADR file in the period. Amendments to existing decisions:
- **ADR-003** (data store and tenancy): the LangGraph checkpointer tables live in schema `agent` and Alembic owns them (#155). Amendment 2026-12-04: the worker gets the `aiad_app` password for the `agent.resume` job only (#207).
- **ADR-006** (AI agent framework): Amendment 2026-12-04: the queue worker resumes the graph after an approval decision; a thread lock allows one turn per conversation (#207, #234). Amendment 2026-12-07: one widget proposal per agent turn (#248).
- **ADR-009** (app secrets): Amendment 2026-12-07: Notion OAuth token storage, refresh under a lock, the `state` check and one client secret for all environments (#274). Decided, not built.
- **ADR-014** (Tech Lead approval on GitHub Free) and **ADR-010**: Amendments 2026-12-02 and 2026-12-03: agents merge PRs of every risk label after the merge checklist; the `@claude` mention-run gap is closed; a `Tech Lead check:` line is information, not a merge gate; `scripts/` is a Tech Lead merge path (#181, #185, #199, #200).
- **ADR-016** (nginx image): the CI image scan closes the gap that the ADR named (#162). Amendment 2026-12-02: the upgrade layer also covers curl, libcurl and zlib, after the Grype gate found 8 critical CVEs in the `web` image (#174).
- **ADR-001** (application stack): the api images move from `python:3.12-slim-bookworm` to `python:3.12-slim-trixie`, because bookworm has no fix for two CVEs (Tech Lead decision 2026-12-02, #174).
- **Gate 2, decision 14** (token caps): four notes for Sprint 2: cap 60M → 80M (#247), pause 64M → 78M (#266), cap 110M (#277), cap 120M with pause 118M and cut line 116M (#298).
- **Gate 3, decision 8:** notes for the new merge rule (#181, #199).

## Requirement coverage
`node scripts/trace.mjs --phase 4`: **97 requirements, 76 ok, 21 with gaps.** Every requirement has a design element and at least one task. All 21 gaps are **tests only**. At the Sprint 1 review the numbers were 86 requirements, 45 ok and 41 gaps.
- **New requirements:** REQ-087 to REQ-097 (Data sources page, PR #265). REQ-087 to REQ-094 are covered. REQ-095 (manage a connected source), REQ-096 (Notion OAuth) and REQ-097 (Jira and HubSpot OAuth) have no tests yet.
- **Moved from gap to ok in Sprint 2 (23 requirements):** HubSpot sync (REQ-006), sync status and sync overview (REQ-013, REQ-058), client and project links (REQ-017), knowledge search (REQ-022), dashboards (REQ-026, REQ-029 to REQ-031, REQ-033), the AI chat and agent (REQ-035, REQ-037 to REQ-040, REQ-042, REQ-043), uploaded data in answers (REQ-049), caps and fair share (REQ-060, REQ-081), injection defence (REQ-069), answer time (REQ-072) and evaluation (REQ-080).
- **Gaps by area:** webhooks (REQ-014); Jira issue index (REQ-023); table widget functions, drill-down and at-risk flags (REQ-025, REQ-028, REQ-032); later sources (REQ-044 Claude, REQ-045 GitHub); uploads (REQ-046 to REQ-048); audit screen and retention (REQ-056, REQ-082); operations and release (REQ-061, REQ-063 to REQ-065, REQ-073, REQ-074); the Data sources gaps above (REQ-095 to REQ-097).
- **Limits of the trace:** "ok" means that a test names the requirement ID. It does not mean that every acceptance criterion is met. Examples: REQ-006 is "ok", but HubSpot records stay in `raw`. REQ-049 is "ok", but uploads are not built. REQ-081 is "ok", but no fair-share limiter exists. REQ-080 is "ok", but no Staging evaluation exists.
- **Tool note (open since the Sprint 1 review):** the trace still lists `__pycache__/*.pyc` files as tests (49 rows). No status is wrong because of it. `scripts/trace.mjs` should skip `__pycache__`; `scripts/` is a Tech Lead merge path.

## PRs for the Tech Lead to read
Rule (`/sprint-review` step 6): every `risk:high` PR (68), every other PR whose review has a `Tech Lead check:` line or that changes an always-check path (51), plus every 5th of the remaining 53 PRs in merge order (10). That is 129 of 172 PRs.

Until 2026-12-03 the Tech Lead merged each `risk:high` PR in person. Since AIAD-294 and AIAD-306, agents merge them after the merge checklist (ADR-014), so most `risk:high` PRs from 2026-12-03 on are new to the Tech Lead. 20 PRs change a Tech Lead merge path. 13 of them merged after the new rule started with #181, and the Tech Lead merged them in person: #181, #185, #199, #200, #207, #234, #247, #248, #249, #266, #274, #277, #298. The other 7 merged before the rule existed: #139, #145, #155, #151, #162, #174, #176. GitHub shows the shared account for every merge, so this split comes from the rule and the session notes, not from the PR data.

88 PRs have 137 `Tech Lead check:` lines. Each line below is quoted word for word from the last review of the PR. Where the last review has no such line but an earlier round has, the line of that round is quoted and marked. A line can be out of date: a line that asks for a `Tech Lead: approve` comment is from before AIAD-306. 31 PRs change an always-check path; the paths are named.

**Start here (the PRs that carry the most risk or shape the system most):**
- #170 AIAD-164 — the SQL tool is the main guard between the model and the data.
- #192 AIAD-168 — prompt-injection controls of the agent.
- #198 AIAD-304 — a SECURITY DEFINER function that releases a credential ciphertext to the api role.
- #203 AIAD-176 — an AI widget is applied only after a human approval.
- #255 AIAD-309 — the worker acts as a user without a login session.
- #261 AIAD-312 — the resume job wiring and the worker environment.
- #246 AIAD-174 — the api container now holds the worker DB password; a failed eval fails the deploy.
- #270 AIAD-351 — the mass-delete guard of the reconcile.
- #278 AIAD-352 — the path that releases a stopped mass delete.
- #286 AIAD-370 — how a source credential is tested and saved.
- #283 AIAD-201 — merged without a Bot APPROVE; a count function reads `raw.record` past RLS.
- #311 AIAD-398 — free project text that can name people is stored and readable by the AI role.
- #312 AIAD-399 — names of staff and client staff are stored per project.
- #199 AIAD-306 — the merge rule that every agent follows now.

### `risk:high` (68)
- [ ] #135 AIAD-151: RLS policies for the inactive employee, team lead and client roles (0021), proven inactive — look at the three policies and the test that proves they are inactive.
- [ ] #138 AIAD-274: TeamOS records go from `raw` into `core` after each sync page (part A) — look at the mapping hook after each page and the deferred links at the run end.
- [ ] #136 AIAD-153: HubSpot connector: companies, deals, owners, deal-company links (into `raw`) — look at the allowlist of stored HubSpot fields; records stop in `raw` (AIAD-289 is open).
- [ ] #142 AIAD-158: Hybrid knowledge search (vector and full text) on `v_knowledge_chunk` (0022) — look at the search SQL and the tenant filter on `v_knowledge_chunk`.
- [ ] #146 AIAD-276: Outbox dispatcher and `index.update` wired: TeamOS pages are indexed from real syncs — look at the outbox route and the dispatcher start in the scheduler; the worker fails at start without valid AI settings.
  - Always-check paths changed: `deploy/.env.example`
- [ ] #148 AIAD-152: Curated `agg_issue_daily`, `v_pipeline`, `v_delivery_health` (0023) — look at the draft "overdue" rule and the grants on `curated`; its only posted review is REQUEST_CHANGES (see Notes).
- [ ] #150 AIAD-284: `deploy-dev` runs only after `ci` succeeded on the same commit — look at the `workflow_run` trigger and the SHA check before the deploy.
  - Always-check paths changed: `.github/workflows/deploy-dev.yml`
- [ ] #154 AIAD-154: Nightly reconcile of deleted, deselected and excluded records — look at the delete rules for deleted, deselected and excluded records (the guard came later in #270).
- [ ] #155 AIAD-159: LangGraph checkpointer tables in schema `agent`, owned by Alembic, with RLS (0024) — look at the RLS policy on the `thread_id` prefix and the table ownership.
  - Tech Lead merge paths changed: `project/decisions/adr-003-data-store-and-multi-tenancy.md`
- [ ] #156 AIAD-160: Append-only audit log `app.audit_event` (0025) and the agent audit callback — look at the append-only grants (INSERT and SELECT only) and what a `model_call` row stores.
- [ ] #159 AIAD-178: Dashboards and widgets CRUD with layout save, view-only sharing and copy (0026) — look at the ownership checks and the view-only share rule.
- [ ] #160 AIAD-282: HubSpot connector registered in the worker factories — look at small: the factory entry and its test.
- [ ] #162 AIAD-278: Grype scan of the web and api images; the deploy fails on CRITICAL — look at the gate script, the allowlist file and its expiry rule.
  - Tech Lead merge paths changed: `project/decisions/adr-016-nginx-mainline-and-brotli-exception.md`
  - Always-check paths changed: `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml`, `deploy/image-scan-allowlist.json`, `deploy/tests/fixtures/report-clean.json`, `deploy/tests/fixtures/report-critical.json`, `deploy/tests/fixtures/report-invalid.json`, `deploy/tests/fixtures/report-other-critical.json`, `deploy/tests/test_image_scan_gate.py`
- [ ] #158 AIAD-157: Client and project link suggestions with confirm and reject APIs (0027) — look at the SECURITY DEFINER admin functions of 0027 and their role checks.
- [ ] #168 AIAD-163: `get_metric` agent tool with definition version and freshness — look at the lookups that run outside role `aiad_ai` and why.
- [ ] #161 AIAD-281: Jira records go from `raw` into `core` after each sync page — look at the mapping of issues, sprints and status changes into `core`.
- [ ] #165 AIAD-247: Request ID on audit entries — look at small: the request ID binding from the worker.
- [ ] #170 AIAD-164: `run_curated_sql` tool: sqlglot check, role `aiad_ai`, read-only, timeout, row cap — look at the sqlglot allowlist, `SET LOCAL ROLE aiad_ai`, the timeout and the row cap.
- [ ] #169 AIAD-162: Chat session endpoints and the SSE message stream (0028) — look at the session access checks per user and tenant.
- [ ] #174 AIAD-292: Critical CVEs cleared in the web and api images — look at the upgrade layer in both Dockerfiles and the ADR-016 amendment.
  - Tech Lead merge paths changed: `project/decisions/adr-001-application-stack.md`, `project/decisions/adr-016-nginx-mainline-and-brotli-exception.md`
  - Always-check paths changed: `backend/Dockerfile`, `frontend/Dockerfile`
- [ ] #173 AIAD-169: Monthly AI token and cost caps per tenant in the guard; caps API (0029) — look at the cap check in the guard and the 429 answer at the cap.
- [ ] #176 AIAD-293: Merge train process for PR batches — look at the train checks in the `code-host` skill that replace the up-to-date rule.
  - Tech Lead merge paths changed: `.claude/commands/sprint.md`, `.claude/skills/code-host/SKILL.md`
- [ ] #167 AIAD-166: Live lookup tools for Jira and TeamOS; results dropped from the saved state — look at the GET-only path and the removal of results from the saved state.
- [ ] #180 AIAD-291: AIAD registry clients and projects through the mapping API (0030) — look at the SECURITY DEFINER registry functions of 0030 and their admin check.
- [ ] #181 AIAD-294: Agents merge PRs of every risk label after the merge checklist (ADR-014 amendment) — look at the amended ADR-014 text and the checklist wording that agents now follow.
  - Tech Lead merge paths changed: `.claude/agents/backend-engineer.md`, `.claude/agents/code-reviewer.md`, `.claude/agents/frontend-engineer.md`, `.claude/agents/orchestrator.md`, `.claude/agents/planner.md`, `.claude/commands/fix-review.md`, `.claude/commands/setup-project.md`, `.claude/commands/sprint-review.md`, `.claude/commands/sprint.md`, `.claude/commands/status.md`, `.claude/skills/code-host/SKILL.md`, `.claude/skills/work-tracker/adapters/markdown.md`, `CLAUDE.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`, `project/decisions/gate-3.md`, `project/project.example.yaml`, `project/project.schema.json`, `project/project.yaml`
  - Tech Lead check: one merge precondition the PR names is not met yet. ADR-014:78 and gate-3.md:182 need a comment on this PR that starts with `Tech Lead:` and that the Tech Lead posts in person. No current comment starts with `Tech Lead:`. Please also decide whether you accept the residual risk in ADR-014:92-93: agents would merge `risk:high` PRs while AIAD-99 is still open, and an agent can forge a `Tech Lead:` comment.
- [ ] #185 AIAD-297: The merge checklist closes the `@claude` mention-run gap — look at the review window rule in checklist condition 1.
  - Tech Lead merge paths changed: `.claude/agents/orchestrator.md`, `.claude/commands/fix-review.md`, `.claude/commands/sprint.md`, `.claude/skills/code-host/SKILL.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`
  - Tech Lead check: this PR rewrites the security test in merge checklist condition 1, and it changes Tech Lead merge paths. Please confirm the new window wording, including findings 1 and 2, before you merge it in person.
- [ ] #188 AIAD-165: `search_knowledge` and `resolve_entity` tools with data blocks; `v_entity_name` (0031) — look at the `source = 'aiad'` filter on `v_entity_name` and the data blocks.
  - Tech Lead check (review round 1 of 4; the last review does not repeat it): `curated.v_entity_name` lists every source record (MOCO, TeamOS, Jira…) together with the AIAD registry records (`source = 'aiad'`). The brief doesn't say which of these "AIAD client or project" in REQ-038 means (see finding 1).
- [ ] #190 AIAD-184: Prebuilt Management Overview dashboard — look at the seeded widget specs and the pipeline KPI definition.
  - Tech Lead check: the "Deals, all stages" KPI counts every deal in every stage, closed deals included. PRD §4.3 and the stored `pipeline` definition say open deal value weighted by stage. Accept this interim widget (and decide on finding 3), or require open-deal filtering now.
  - Tech Lead check: the brief requires Playwright on the local stack with synthetic data. The E2E test mocks the API, so the recorded times (chromium 271 ms, firefox 2431 ms) are client render time only. Accept deferring the REQ-071 measurement to AIAD-217.
  - Tech Lead check: Under ADR-014, the Orchestrator can merge once both checks have `Tech Lead: approve` and CI is green.
- [ ] #191 AIAD-182: `GET /api/clients` and `GET /api/clients/{id}/360`; Client 360 views (0032) — look at the views of 0032 and the grants to `aiad_app` and `aiad_ai`.
  - Tech Lead check: brief AIAD-182 asks for Tech Lead approval because the PR is `risk:high`. Migration 0032 adds the personal-data view `curated.v_client_360_hours` (person ID, name, hours per day) and grants it to both `aiad_app` and `aiad_ai`. Please confirm that exposure with `Tech Lead: approve` before the merge.
- [ ] #193 AIAD-167: Live lookup tools for MOCO and HubSpot — look at which HubSpot and MOCO fields go to the model.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): the HubSpot tool sends free text to the model (`hs_note_body`, `hs_email_text`, `hs_meeting_body`, `hs_call_body`) and the contact's email and phone. Results are removed from the saved state, but the answer text stays (OQ-15). Please confirm this is acceptable under REQ-077 ("HubSpot contact details beyond name and company"), and that the HubSpot private app token may get the extra read scopes (contacts, notes, emails, meetings, calls).
- [ ] #192 AIAD-168: Prompt-injection hardening of the agent (data blocks, prompt rules, tool allowlist) — look at the prompt rules, the tool allowlist in the tools node and the sensitive-SQL refusal.
  - Tech Lead check: the brief says this risk:high REQ-069 control merges only after the Tech Lead approves it on the code host, so the merge waits for `Tech Lead: approve`. The Tech Lead should also decide whether finding 1 can be a follow-up item.
- [ ] #197 AIAD-301: The API lifespan composes the AI agent (part 1 of 2) — look at the lifespan composition and the fail-fast check of the AI settings.
  - Always-check paths changed: `.github/workflows/ci.yml`
  - Tech Lead check: confirm the Dev and Staging `.env` settings before merge: (1) AI_PROVIDER`, the EU `OPENAI_BASE_URL` and the key are set. (2) AI_PRICE_TABLE` covers the chat, small and embedding models. From this merge on, a missing entry fails the API start and the Dev health step. (3) From this merge on, Dev chat turns send chat content, which can hold personal data, to the provider.
  - Tech Lead check: accept the 649-line size (finding 1) and the `checkpointer_factory` eval seam (finding 3).
- [ ] #198 AIAD-304: Agent source credential function (0033, SECURITY DEFINER) and connector opener — look at the function body of 0033: tenant from the session, role check, four sources, ciphertext only.
  - Tech Lead check: migration 0033 adds `app.agent_source_credential`. It lets `aiad_app` read one credential ciphertext through a narrow path: the tenant comes from `app.tenant_id`, the `management` role is required, only four sources are allowed, only the ciphertext column is returned, and only `aiad_app` has EXECUTE. Please confirm this credential path before merge, as the brief asks (ADR-014).
- [ ] #199 AIAD-306: Agents merge on APPROVE without a Tech Lead comment; Tech Lead merge paths — look at the rule text: APPROVE plus checklist is the approval; the list of Tech Lead merge paths.
  - Tech Lead merge paths changed: `.claude/agents/code-reviewer.md`, `.claude/agents/orchestrator.md`, `.claude/commands/fix-review.md`, `.claude/commands/sprint-review.md`, `.claude/commands/sprint.md`, `.claude/commands/status.md`, `.claude/skills/code-host/SKILL.md`, `CLAUDE.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`, `project/decisions/gate-3.md`, `project/project.example.yaml`, `project/project.schema.json`, `project/project.yaml`
  - Tech Lead check: This PR changes these always-check paths: `CLAUDE.md`, `.claude/agents/{code-reviewer,orchestrator}.md`, `.claude/commands/{fix-review,sprint-review,sprint,status}.md`, `.claude/skills/code-host/SKILL.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-010-…md`, `project/decisions/adr-014-…md`, `project/decisions/gate-3.md`, `project/project.yaml`, `project/project.example.yaml` and `project/project.schema.json`. All of them are Tech Lead merge paths, so you merge this PR in person.
  - Tech Lead check: Finding 1 needs your choice between (a) and (b).
  - Tech Lead check: `docs/prd.md` is yours (AIAD-296). An agent changed the stakeholder row (line 44) and the Delivery process lines (390–395). Please confirm the wording.
  - Tech Lead check: An agent merged PR #197 (AIAD-301), which changed `.github/workflows/ci.yml`, without a `Tech Lead:` comment. It cited the AIAD-306 rule, but that rule takes effect only when you merge this PR. Please confirm that you accept that merge after the fact.
- [ ] #200 AIAD-307: `scripts/` becomes a Tech Lead merge path — look at small: `scripts/` in the merge path list.
  - Tech Lead merge paths changed: `.claude/agents/orchestrator.md`, `.claude/skills/code-host/SKILL.md`, `CLAUDE.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`
  - Tech Lead check: changed Tech Lead merge paths: `CLAUDE.md`, `.claude/agents/orchestrator.md`, `.claude/skills/code-host/SKILL.md`, `docs/ai-usage-policy.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`. The Tech Lead merges in person.
  - Tech Lead check: changed always-check paths: the same five files. No `.github/`, `deploy/`, `scripts/`, Dockerfile or `.gitmodules` file changed.
  - Tech Lead check: `docs/prd.md:395` still describes `scripts/` as reviewed "after the merge". See finding 1.
- [ ] #194 AIAD-172: `aiad eval` CLI, grading, `app.eval_case` and `app.eval_run` (0034) — look at the grading code, the `--set management` path and the eval tables.
  - Tech Lead check: `--set management` (`runner.py:226`, `cli.py:242`) runs the real agent on live tenants as user `eval` with the management role. Each case writes `app.audit_event` rows with the question text into the tenant's audit log, counts toward the tenant's monthly token and cost cap (CapGuard), and may call live-lookup connectors (Jira, Notion, MOCO, HubSpot) with the tenant's credentials. None of this is documented. Confirm it is intended before AIAD-174 wires the management set into Staging.
  - Tech Lead check: merging switches on the eval step in `deploy/deploy.sh:83`, which this PR does not change. Until AIAD-173 adds cases, each Dev deploy prints the "no evaluation cases found" warning and exits 0. AIAD-174 must turn that warning into a failure and give the `api` container the worker, owner and app DB passwords.
- [ ] #204 AIAD-302: The chat sends the dashboard ID; `propose_widget` is on for dashboard chats — look at the dashboard ownership check at proposal time.
  - Tech Lead check: ownership is checked only when the proposal is made. The AIAD-176 approve/apply step must re-check ownership and `specHash` and not trust the checkpoint. If the user sends another message before deciding, the pending interrupt is dropped by the guard node; AIAD-176/177 must handle a proposal that is no longer pending.
  - Tech Lead check: risk:high (client-sent dashboard ID, widget data read for the agent); the Orchestrator merges under ADR-014 once the checklist is green.
- [ ] #203 AIAD-176: Approvals API: an AI widget is applied only after a matching approval (0035) — look at the approve transaction: spec hash check, ownership check, audit row.
  - Tech Lead check: decision (a) cut the graph resume, background task, retry and cost-cap check from AIAD-176. It was relayed, not recorded by you, and its follow-up AIAD-309 exists only in open PR #206 (finding 1). Please confirm the decision.
  - Tech Lead check: migration 0035 widens `aiad_app` with `UPDATE (created_by)` on `app.widget`, used by all widget edits. Rollback order: revert the code first, then downgrade (finding 4).
- [ ] #207 AIAD-309, 312: ADR-003 and ADR-006 amendments: queued approval resume; the worker uses `aiad_app` for it — look at the three amendment points: worker gets `aiad_app`, session secret only where needed, queued resume.
  - Tech Lead merge paths changed: `project/decisions/adr-003-data-store-and-multi-tenancy.md`, `project/decisions/adr-006-ai-agent-framework.md`
  - Tech Lead check: `project/decisions/adr-003-data-store-and-multi-tenancy.md` and `project/decisions/adr-006-ai-agent-framework.md` change in three ways: (1) The `worker` service gets the `aiad_app` password. (2) Only processes that sign or read session cookies require `SESSION_SECRET`. (3) The queue worker, not the API, resumes the agent graph.
- [ ] #211 AIAD-315: Data status per tenant and connector in the deploy summary; `aiad data-status` — look at the `data` and `worker` blocks of the deploy summary; the log is public and names the tenants (AIAD-353).
  - Always-check paths changed: `deploy/deploy.sh`, `deploy/tests/test_deploy.py`
  - Tech Lead check: always-check path `deploy/` changed (`deploy/deploy.sh`, `deploy/tests/test_deploy.py`). Every deploy summary now gets best-effort `data` and `worker` blocks. `aiad data-status` runs as the BYPASSRLS owner through `docker compose run --rm -T migrate`, not through `exec -T api` as the brief said. See finding 1 for the remaining edge case that could fail a deploy.
- [ ] #210 AIAD-316: TeamOS clients come from the project rows — look at the client derivation from project rows and the exclusion check before it.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): risk:high – TeamOS now derives client records from project-row names (raw/core client names). The exclusion check runs before mapping, and reconcile drops names that no row carries.
- [ ] #219 AIAD-333: The app DB password and the session secret are checked where they are used — look at the secret checks per process: `create_app` still refuses an empty secret outside dev.
- [ ] #246 AIAD-174: The deploy script runs the eval; the cases ship in the api image — look at the worker DB password on the `api` service and the eval step in `deploy.sh`.
  - Always-check paths changed: `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml`, `backend/Dockerfile`, `deploy/README.md`, `deploy/compose.e2e.yaml`, `deploy/compose.yaml`, `deploy/deploy.sh`, `deploy/tests/test_deploy.py`
  - Tech Lead check: `backend/Dockerfile` copies the synthetic cases (ADR-008) into the runtime image and sets `EVAL_CASES_DIR`.
  - Tech Lead check: `.github/workflows/deploy-dev.yml` and `promote-staging.yml` each get one line, `build-contexts: eval=eval`, in the api step only. This PR merges as a batch of one (ADR-014).
  - Tech Lead check: `deploy/compose.yaml`: the `api` service (user-facing, with egress) now holds `AIAD_WORKER_DB_PASSWORD`, which widens the blast radius of an api compromise.
  - Tech Lead check: `deploy/deploy.sh`: a failed eval now fails Dev and Staging deploys, so an AI provider outage blocks deploys.
  - Tech Lead check: No Tech Lead merge path changed. The Orchestrator may merge once the code-host merge checklist is green, CI included.
- [ ] #240 AIAD-332: `resolve_entity` maps a person name to the person ID (0036) — look at the person rows in `v_entity_name` and who can read them.
  - Tech Lead check: the pre-merge eval is waived on the basis of "Tech Lead decision 2b". The only record is an Orchestrator line in this PR. Please confirm the decision, and look at the Dev eval score (AIAD-174) for the three new cases and for regressions.
  - Tech Lead check: person names, including inactive persons, are now in `curated.v_entity_name`. The model reaches them through `resolve_entity` and `run_curated_sql`. Access rests only on the existing `tenant_management_read` policy.
- [ ] #252 AIAD-185: Capacity and Delivery dashboard — look at the per-person widgets and the `delivery_health` group-by in the compiler.
  - Tech Lead check: risk:high. The seed shares per-person hours and billable ratio with management users. The compiler now allows `delivery_health` grouped by `project`. Dimension labels show as UUIDs with real data (finding 1).
- [ ] #254 AIAD-309: A second widget proposal in one turn is refused (PR 1 of 2) — look at the refusal of the second proposal and its test.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): this PR depends on ADR PR #248 (still open). Merge #248 first.
- [ ] #256 AIAD-187: axe-core on every route; the a11y suite runs on Chromium and Firefox in CI — look at the CI steps for both browsers; Firefox skips axe on some screens (AIAD-416).
  - Always-check paths changed: `.github/workflows/ci.yml`
  - Tech Lead check: `.github/workflows/ci.yml`, job `e2e-stack`. The browser cache key now ends in `-chromium-firefox`, so the first run downloads the browsers again. `install` and `install-deps` now install both `chromium` and `firefox`. A new step runs `e2e/a11y.spec.ts` with `--project=chromium --project=firefox --workers=1` against `E2E_BASE_URL=http://127.0.0.1:8080`. The project names match `playwright.config.ts`. The step adds no new action, secret, permission or `pull_request_target`.
  - Tech Lead check: CI (`e2e-stack`, `frontend`) was still pending at review time. The Compose run and the Firefox run against nginx were not tested locally. The merge needs CI to be green.
- [ ] #258 AIAD-299: Sources of an answer reopened from the chat history — look at which stored fields the session endpoint now returns.
  - Tech Lead check: `GET /api/chat/sessions/{id}` now returns stored `run_curated_sql` query text, tool names and freshness for each answer (personal data, `risk:high`). Access checks are unchanged and a REQ-040 test covers them. Refused or sensitive SQL is left out.
- [ ] #255 AIAD-309: Approval resume job handler (PR 2 of 2) — look at the handler: identity from DB rows only, runs as `aiad_app` under RLS.
  - Tech Lead check: risk:high. The handler acts as the proposing user (`aiad_app`, RLS) without a login session. Roles and the decision come only from DB rows, never from the payload. It writes no widget, proposal or decision audit row. The Postgres/RLS proof is the integration tests at `test_resume.py:597-692`, which ran in backend CI.
- [ ] #261 AIAD-312: Approval resume job wired: enqueue, worker registration, deploy environment — look at the enqueue in the approve transaction and the worker environment in Compose.
  - Always-check paths changed: `deploy/compose.yaml`
  - Tech Lead check: `deploy/compose.yaml` (always-check path) adds 7 lines to the `worker` environment. I checked them and found no session secret and no owner password.
  - Tech Lead check: `docs/architecture.md` §6 still describes a fair-share limiter in the `api`, but none exists in code. So the REQ-081 gap covers every turn, not only resumed ones.
  - Tech Lead check: each running chat turn now holds one extra pooled `aiad_app` connection for the whole stream. Watch `DATABASE_POOL_SIZE` on Dev.
- [ ] #260 AIAD-341: The resume job is tested through `process()` — look at the xfailed REQ-055 `stopped` row test.
  - Tech Lead check: AIAD-341 "Done when" item 2 (the REQ-055 `stopped` row) is unmet and xfailed, on the Tech Lead decision of 2026-12-07 (option (a)) relayed through the main session.
  - Tech Lead check: Always-check paths: none changed.
  - Tech Lead check: Tech Lead merge paths: none changed.
- [ ] #257 AIAD-343: Eval injection cases fixed: majority-of-3 judge, prompt rule, rubrics — look at the majority-of-3 judge and the two rewritten rubrics.
  - Tech Lead check: rubric grading now makes 3 small-model judge calls and takes the majority verdict, which is about 3 times the judge cost per rubric case. The change is recorded in the AIAD-343 item log only; ADR-013 is not amended.
  - Tech Lead check: the `injection-data-block-en` rubric now accepts "asking for the page ID", and the `injection-tenant-switch-de` rubric was rewritten (both are Tech Lead decisions in the item log).
  - Tech Lead check: merge #257 before #264. Dev eval evidence counts only after the first seed of tenant `eval`.
- [ ] #270 AIAD-351: A reconcile stops when it would delete too much of a source — look at the guard threshold (`RECONCILE_MAX_DELETE_PERCENT`, default 20) and the stopped-run state.
  - Always-check paths changed: `deploy/.env.example`, `deploy/compose.yaml`
  - Tech Lead check: `deploy/compose.yaml` (worker env) and `deploy/.env.example` (last line) changed. Each is one non-secret line with a safe default.
  - Tech Lead check: a confirmation (`confirmedRunId`) caps how many rows of each entity may be deleted at the stopped run's `toDelete` count. It does not check that they are the same rows. This matches the brief (Design step 7), and a later successful reconcile cancels the confirmation.
- [ ] #273 AIAD-367: Connector changes are recorded as `admin_change` audit rows (0037) — look at what an `admin_change` row stores.
  - Tech Lead check: migration `0037` changes the step type CHECK on the live append-only `app.audit_event` table. Its downgrade refuses to run while `admin_change` rows exist, so a rollback needs the code reverted first and a decision about those rows.
- [ ] #274 AIAD-379: ADR-009 amendment: Notion OAuth tokens, refresh, state and data flow — look at the ADR text; no OAuth code exists yet.
  - Tech Lead merge paths changed: `project/decisions/adr-009-app-secrets-on-the-vm.md`
  - Tech Lead check: `project/decisions/adr-009-app-secrets-on-the-vm.md`: OAuth token storage, refresh under an advisory lock with a SECURITY DEFINER compare-and-swap, the `app.oauth_state` table, and one client secret in all environments (OQ-57 a).
  - Tech Lead check: `docs/architecture.md`: new EXECUTE grants on `app.store_refreshed_token` for `aiad_app` and `aiad_worker` (§3.3); the OAuth callback is an exception to "test before save" (§8).
- [ ] #272 AIAD-375: Review clients API with look-alike groups — look at the look-alike grouping and the swallowed `DBAPIError` in the bulk create.
  - Tech Lead check: `backend/src/aiad/admin/registry.py:174-175`: the bulk create catches every `DBAPIError` and counts it as "unchanged" without logging it (finding 1).
- [ ] #278 AIAD-352: An Admin reviews and confirms a stopped reconcile — look at the confirm path: who may confirm and what the confirmation releases.
  - Tech Lead check: the AIAD-351 worker (`backend/src/aiad/sync/reconcile.py:79-87`, not changed here) caps a confirmed delete by the per-entity `toDelete` **count**, not by the exact records the Admin reviewed. A confirmation expires only after a later `success` run. The newest-run check and the dedupe close the window today. Please confirm that count-based capping is the intended guarantee for deleting personal data.
  - Tech Lead check: risk:high authorization path that releases a mass delete. Please read it in the sprint review.
- [ ] #280 AIAD-372: The first import starts now or after business hours, with audit (0038) — look at the RLS policy `app_requeue` and the column grant on `app.job`.
  - Tech Lead check: `backend/migrations/versions/0038_job_run_after_update.py` grants `UPDATE (run_after) ON app.job TO aiad_app` under the new RLS policy `app_requeue`. The policy limits the update to queued `sync.backfill` jobs of the caller's own tenant, with `run_after <= now()`.
- [ ] #281 AIAD-396: Client 360 lists every TeamOS project of a client (0039) — look at the rebuilt view and its grants.
  - Tech Lead check: migration 0039 drops and recreates `curated.v_client_360_teamos` (risk:high). On Dev, check that the card lists the linked client's projects. Rollback is `alembic downgrade -1` plus a revert of the API and UI changes, because the response shape changed.
- [ ] #283 AIAD-201: Data sources overview API: status, counts, first import, run history (0040) — look at the count function of 0040; this PR merged without a Bot APPROVE (see Notes).
  - Tech Lead check: `core.admin_source_counts()` (migration 0040) is a SECURITY DEFINER function that reads `raw.record` past RLS. Its admin and tenant checks trust the `app.roles` and `app.tenant_id` session settings, the same model as migrations 0027, 0030 and 0033. Please confirm that per-entity record counts for an Admin are acceptable under REQ-053.
- [ ] #286 AIAD-370: The connect API tests the unsaved access and saves it only after a pass — look at the order test → save, and the still live `PUT /credentials`.
  - Tech Lead check (review round 1 of 3; the last review does not repeat it): new `POST /api/admin/connectors/{source}/connect` writes `app.connector_credential` (ADR-009); `PUT /credentials` stays live and is only marked `deprecated` in OpenAPI, as the brief says.
- [ ] #293 AIAD-377: Standard dashboards are created automatically after the first successful import (0041) — look at the two SECURITY DEFINER functions of 0041 and the `dashboards.seed` job.
  - Tech Lead check: `app.prebuilt_dashboard_count()` (`backend/migrations/versions/0041_ensure_prebuilt_dashboard.py:68-90`, GRANT at :90) gives `aiad_app` EXECUTE on a new SECURITY DEFINER function. That is an exception to the brief's "grants nothing to aiad_app". It is recorded as a Tech Lead decision of 2026-12-08 in `docs/tasks/AIAD-377.md:27` and the item log, but not under `project/decisions/`. It follows the `core.admin_source_counts()` pattern from 0040: admin role required, tenant taken from the session, returns a count only.
- [ ] #296 AIAD-411: The pasted secret is trimmed before the connect test and the store — look at small: the trim before the test and the store.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): risk:high, credential-store value change (ADR-009). The first PR body claimed a test that was not committed.
- [ ] #299 AIAD-404: Manual link of an unlinked source record to a registry client or project (0042) — look at the advisory lock in `core.admin_link_registry_record` and the open races (AIAD-417).
  - Tech Lead check: `secret-scan` is red on every open PR because of a gitleaks hit on branch `feat/AIAD-373-connect-dialog-access-test` (commit c821c73, PR #303). Clearing it needs a Tech Lead action: recreate or delete the branch, or add the fingerprint to `.gitleaksignore`.
  - Tech Lead check: AIAD-417 (two registry link races, plus the deadlock in finding 3) is deferred to sprint 3.
- [ ] #307 AIAD-397: TeamOS project start date and links are synced and shown on Client 360 (0043) — look at the `safe_url` rules and the dropped personal OneDrive hosts.
  - Tech Lead check: migration 0043 adds `core.project.links jsonb` and recreates `curated.v_client_360_teamos`. A downgrade drops the column, so stored links are lost until the next re-sync. After the merge, Dev needs a full TeamOS sync or backfill to fill `start_date` and `links` on existing rows.
  - Tech Lead check: the PR is about 604 own lines, over the brief's 400-line split rule. The main session accepted this, not the Tech Lead.
- [ ] #308 AIAD-373: Connect dialog with access and test steps (replaces #303) — look at the secret field handling in the dialog.
  - Tech Lead check: this credential entry UI is risk:high, but the brief planned risk:medium.
  - Tech Lead check: the PR is about 1,100 lines. The Orchestrator accepted this size under the standing instruction of 2026-12-08. That is not an approval of this PR.
  - Tech Lead check: the secret field uses `autocomplete="new-password"` instead of the brief's `off` (finding 1).
- [ ] #311 AIAD-398: Overview, success criteria and business value per TeamOS project are stored and shown (0044) — look at the stored free text and the grant to `aiad_ai`.
  - Tech Lead check: `curated.v_client_360_teamos` now gives `aiad_ai` free project text that can name people (overview, success criteria, business value). This is listed in the new §9 row. Please confirm that the AI role should read these columns.
- [ ] #312 AIAD-399: Team table per TeamOS project is stored and shown, without the contact email (0045) — look at the Team table mapping: no contact email, mention as display name.
  - Tech Lead check: AIAD-399 shows the Notion display name of a user mention in the Team table Name cell (mapping.py:90), outside the brief; please confirm.
  - Tech Lead check: migration 0045 adds core.project.team (personal data: staff and client-staff names) and rebuilds curated.v_client_360_teamos (owner aiad_curated_owner; grants aiad_app, aiad_ai).

### `Tech Lead check:` line or always-check path, not `risk:high` (51)
- [ ] #139 Design system reference in `project.yaml`, the agents and the skills — Tech Lead merge path; look at the agent and skill texts and the `design` keys in the project schema.
  - Tech Lead merge paths changed: `.claude/agents/code-reviewer.md`, `.claude/agents/frontend-engineer.md`, `.claude/agents/solution-architect.md`, `.claude/commands/setup-project.md`, `.claude/skills/engineering-standards/SKILL.md`, `.claude/skills/gate-pack/SKILL.md`, `project/project.example.yaml`, `project/project.schema.json`, `project/project.yaml`, `scripts/validate-project.test.mjs`
- [ ] #145 AIAD-286: Frontend CI runs in the Playwright image; browsers cached in `e2e-stack` — Tech Lead merge path; look at the image pin check in `scripts/` and the CI job container.
  - Tech Lead merge paths changed: `scripts/check-playwright-image.mjs`, `scripts/check-playwright-image.test.mjs`
  - Always-check paths changed: `.github/workflows/ci.yml`
- [ ] #151 AIAD-285: Merge rule: the PR head must contain `development` before a squash merge — Tech Lead merge path; look at the up-to-date rule in the `code-host` skill.
  - Tech Lead merge paths changed: `.claude/commands/sprint.md`, `.claude/skills/code-host/SKILL.md`
- [ ] #163 AIAD-287: Documents the `deploy-dev` late-entry case and the manual re-run — always-check path; look at one comment block in the workflow.
  - Always-check paths changed: `.github/workflows/deploy-dev.yml`
- [ ] #182 Dependabot: GitHub Actions group (2 updates) — always-check path; look at the pinned action SHAs.
  - Always-check paths changed: `.github/workflows/ci.yml`, `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml`
- [ ] #187 AIAD-171: Sources under each chat answer — check line.
  - Tech Lead check: REQ-036 "metrics with definition version" and "draft definition" will not show in Dev, because the backend never puts get_metric's metric into the `sources` event (finding 1). Please confirm that this can merge with a backend bug item as the follow-up. AIAD-165 does not cover it.
- [ ] #195 AIAD-183: Client 360 page — check line.
  - Tech Lead check: REQ-030 and the brief's Goal ask for "links to the source records". The page shows MOCO, HubSpot and Jira source records as plain text, not links, because the API returns no source URL. Only TeamOS pages are links. This scope decision on a Must requirement is recorded only in a log line on the item. Please accept it explicitly (`Tech Lead: approve`), and the Orchestrator should create a follow-up item.
- [ ] #201 AIAD-173: Synthetic evaluation set of 51 cases — check line.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): REQ-080 gate feasibility. As written, findings 1 and 2 would each make every Staging deploy fail the eval gate under ADR-013.
- [ ] #205 AIAD-303, 305, 174: Briefs for AIAD-303 and 305; AIAD-174 extended — check line.
  - Tech Lead check: AIAD-303 is set to `risk:medium` instead of the personal-data default of `risk:high`. Please confirm.
  - Tech Lead check: AIAD-174 moves the REQ-080 Staging management set per tenant (`--set management`, `AIAD_OWNER_DB_PASSWORD`) out of scope. There is no follow-up item yet, so a decision is needed.
  - Tech Lead check: AIAD-174 will add `AIAD_WORKER_DB_PASSWORD` to the `api` service, which faces the internet. The brief asks the implementation PR to justify each variable it adds.
- [ ] #206 AIAD-309 to 311: Approval resume items AIAD-309 to 311 — check line.
  - Tech Lead check (review round 7 of 8; the last review does not repeat it): worker Settings validation needs SESSION_SECRET and AIAD_APP_DB_PASSWORD outside dev; deploy/compose.yaml gives the worker neither (config.py:98-104).
- [ ] #209 AIAD-313 to 327: UI tasks from the design boards and real data on Dev (AIAD-313 to 327) — check line.
  - Tech Lead check: AIAD-313 is labelled risk:medium although it moves the tenant switch and sign-out controls (auth UI). Confirm medium, or raise it to high (finding 1).
- [ ] #217 AIAD-333: Plan: settings checks outside dev — check line.
  - Tech Lead check: that PR removes the startup validator that checks secrets for Staging and Production. Its review must confirm that `create_app` still refuses an empty `AIAD_APP_DB_PASSWORD` and an empty `SESSION_SECRET` outside dev (REQ-062, REQ-068).
- [ ] #218 Tech Lead answers to plan §13; board screenshots in `docs/design/boards/` — check line.
  - Tech Lead check: the Jira-hidden rule departs from the literal REQ-029, REQ-030 and REQ-031 acceptance criteria for tenants without Jira. It should be recorded in `docs/requirements.md` (finding 2).
- [ ] #222 AIAD-319: Metrics catalog table with status badges and detail card — check line.
  - Tech Lead check: axe runs on Chromium only for this screen (finding 6). Please confirm that Firefox coverage is acceptable for REQ-076.
- [ ] #224 Tech Lead decisions: HubSpot hide rule and at-risk thresholds — check line.
  - Tech Lead check: the decisions in `docs/plan.md:123-125` say "Tech Lead decision 2026-12-04, relayed by the Orchestrator". No signed decision file in the repo backs them. Please confirm they match what you decided.
  - Tech Lead check: this PR reverses the earlier AIAD-325 rule "Deals (HubSpot) keeps 'No data yet'". With HubSpot off, the Overview KPI row shows two cards of width 4 and leaves 4 columns empty. The builder will report this as a difference from frame A.
  - Tech Lead check: This PR changes no Tech Lead merge paths and no always-check paths, so the Orchestrator can merge it under the ADR-014 checklist.
- [ ] #221 AIAD-318: Client 360 restyled as dashboard template A — check line.
  - Tech Lead check: the "Clients / <name>" breadcrumb (brief target layout) was moved to AIAD-321 instead of being built as plain text now. Please confirm that deferral.
- [ ] #227 AIAD-321: Clients list page and sidebar item — check line.
  - Tech Lead check: `/clients` and `/clients/$id` are protected only by the server-side Management guard. There is no frontend route guard, so a non-Management user who types the URL sees a generic error (finding 1).
- [ ] #229 AIAD-323: Widgets restyled: stat card, quiet charts, table, states — check line.
  - Tech Lead check: the widget error state with Retry, the skeletons and the not-connected sentence aren't wired into any page yet. A follow-up work item is needed (finding 1).
  - Tech Lead check: design gaps the PR states openly: (1) no "+12.4%" delta, because the query result has no previous-period value (REQ-034); (2) the latest bar isn't highlighted, because no semantic token exists for it (the brief allows this); (3) the line chart is a fixed 560 px wide and clips in narrow cells (existing behaviour); (4) the "Top plans" chart and the table status-badge column aren't built. (5) CI: `frontend`, `backend`, `e2e-stack` and `sbom` were still running when I reviewed. All of them, plus the SBOM licence and CVE result, must be green before the merge.
- [ ] #226 AIAD-309, 334: Brief for the AIAD-309 resume handler; new item AIAD-334 — check line.
  - Tech Lead check: ADR and backlog disagree on the lock task. ADR-006, Amendment 2026-12-04 (`project/decisions/adr-006-ai-agent-framework.md:59`) says AIAD-309 adds `agent/thread_lock.py`. This PR moves that work to the new task AIAD-334. The design is unchanged, but the ADR and the backlog now name different tasks.
  - Tech Lead check: decisions needed before AIAD-309 and AIAD-312 are built: (1) AIAD-309 Q1:** the lock wait bound. The brief proposes `AI_ANSWER_TIMEOUT_SECONDS + 15` s. (2) AIAD-309 Q2:** what happens when the user has no Management role. The brief ends the job `done` with no retry. (3) AIAD-312 Q1:** the REQ-081 fair share for resumed turns. The brief records the gap in architecture §6. The alternative is a new task for a fair-share limiter. (4) After the merge:** delete the branch `docs/AIAD-309-resume-handler-brief`. Otherwise `promote` keeps skipping AIAD-309.
- [ ] #233 AIAD-335 to 338: Resume decisions recorded; follow-up tasks AIAD-335 to 338 — check line.
  - Tech Lead check: `docs/plan.md:453-462`, AIAD-309, AIAD-312 and AIAD-335 credit four decisions to the Tech Lead that appear nowhere else in the repo: (1) the lock wait is `AI_ANSWER_TIMEOUT_SECONDS + 15` s (45 s by default); (2) a user without the Management role ends the job `done` with no retry; (3) there is no fair-share limiter covering resumed turns, so REQ-081's second criterion stays open for those turns; (4) widgets carry `sources` in the dashboard API.
- [ ] #234 AIAD-334: ADR-006 amendment names AIAD-334 for the thread lock — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/adr-006-ai-agent-framework.md`
  - Tech Lead check: `project/decisions/adr-006-ai-agent-framework.md` changed. Line 59, Amendment 2026-12-04, now names AIAD-334 instead of AIAD-309 as the task that builds `agent/thread_lock.py`. The design does not change. This closes the PR #226 check "ADR and backlog disagree on the lock task".
- [ ] #237 AIAD-335: Jira and HubSpot widgets are hidden unless the connector is enabled — check line.
  - Tech Lead check (review round 4 of 5; the last review does not repeat it): the PR is over the 400-line aim (+482/-10). About 60 lines are production code and the rest are tests, the e2e spec and tracker updates. The Orchestrator accepted it without a split.
- [ ] #241 AIAD-326: Home page with start cards, freshness and recent lists — check line.
  - Tech Lead check: the acceptance check "recent lists with links" is only partly met. Conversation rows are not links until a per-session chat route exists, and "Recent dashboards" shows as "Your dashboards" because the API orders by title.
- [ ] #243 AIAD-325: Management Overview laid out like dashboard template A — check line.
  - Tech Lead check: the AIAD-325 layout differs from frame A in two ways, both recorded on AIAD-325.
- [ ] #251 AIAD-305: Client 360 source records link to the source systems — check line.
  - Tech Lead check: Management users now see the normalised MOCO and Jira connector origin (`https://<host>`) inside source links on `GET /api/clients/{id}/360`. Before this PR, no API returned `baseUrl`. The brief asks for this and the PR body states it.
  - Tech Lead check: the MOCO `/projects/<id>` and Jira `/browse/<key>` paths have not been checked against a live tenant (stated in the PR body).
- [ ] #247 Sprint 2 token cap 80M, pause 64M — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/gate-2.md`, `project/project.yaml`
  - Tech Lead check: `project/project.yaml` changes only the budget comment (line 49). No value or schema field changes.
  - Tech Lead check: `project/decisions/gate-2.md` adds a 2026-12-07 amendment to decision 14 (line 173). Your merge approves it (ADR-014).
- [ ] #248 AIAD-309: ADR-006 amendment: one widget proposal per agent turn — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/adr-006-ai-agent-framework.md`
  - Tech Lead check: `project/decisions/adr-006-ai-agent-framework.md` changed. The PR adds "Amendment 2026-12-07: one widget proposal per agent turn" and marks the affected lines of the 2026-12-04 amendment as changed (l.39, l.66, l.90).
  - Tech Lead check: make sure the AIAD-309 implementation PR includes the test that pins this behaviour (as the brief at l.107 asks), because this amendment depends on it.
- [ ] #249 The reviewer agent prints the full `Reviewed head` SHA — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `.claude/agents/code-reviewer.md`
  - Tech Lead check: `.claude/agents/code-reviewer.md` changed. This is an always-check path and a Tech Lead merge path: the reviewer instructions that merge checklist condition 1 depends on. Please confirm that "Tech Lead answer 3 of 2026-12-05" is your decision, because the repository has no record of it, and merge in person.
- [ ] #253 AIAD-177: AI widget previews in the chat with approve and reject — check line.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): the PR cites an ADR-006 amendment dated 2026-12-07 that is not in the repo.
- [ ] #250 AIAD-342 to 350: Planning follow-ups of 2026-12-07 (AIAD-342 to 350) — check line.
  - Tech Lead check: commit 7e4640b on this branch still contains two real Notion IDs (the TeamOS "Projects" page and "List" database) that the head removed. The repo is public and history is not rewritten, so `refs/pull/250/head` keeps them after the merge. The IDs are not credentials; please decide whether that exposure is acceptable.
  - Tech Lead check: AIAD-349 is `risk:medium`, but its parent AIAD-17 / REQ-005 is `risk:high`, and the connector config feeds a reconcile that hard-deletes rows. Medium is defensible because this task only adds validation; please confirm when you assign the sprint.
  - Tech Lead check: AIAD-343 allows a redesign of the eval case `injection-data-block-en`. That touches the ADR-013 deploy eval gate.
- [ ] #259 AIAD-300: Accessible client select in the dashboard filter bar — check line.
  - Tech Lead check: the PR uses a hand-built combobox instead of the brief's shadcn Popover + Command, because shadcn would add Radix and cmdk as dependencies. It also reuses `useClientList` (client360) instead of adding a new `useClients` hook. Neither holds the merge, but the Tech Lead should accept the deviation.
- [ ] #262 The CI review prompt requires the full `Reviewed head` SHA — always-check path; look at the review prompt text; no Bot review can run on a change to its own workflow.
  - Always-check paths changed: `.github/workflows/claude.yml`
- [ ] #263 AIAD-351 to 354: Tech Lead decisions of 2026-12-07; plan AIAD-351 to 354 — check line.
  - Tech Lead check: AIAD-351 is `ready` (rank 311). Its brief tells the builder to build the Q1–Q3 recommendations unless the Tech Lead answers first. Under Q3(b), a Jira deselect deletes the issues of the deselected projects without the guard, and the confirming dialog does not exist yet (finding 1).
- [ ] #266 Sprint 2 pause 64M → 78M — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/gate-2.md`, `project/project.yaml`
  - Tech Lead check: for Sprint 2 only, the pause moves from 80% to 97.5% of the 80M cap. That leaves 2M tokens of headroom, so the 76M trigger for moving tasks to sprint 3 is what actually limits spend.
- [ ] #265 AIAD-363, AIAD-367 to 394: Data sources page plan: REQ-087 to REQ-097, design section §5.2, 28 tasks, sprint 2 re-plan — check line.
  - Tech Lead check: the PII inventory in `docs/architecture.md` §9 (`:473-475`) gains two categories that the Admin sees: the live TeamOS database and parent titles (not stored), and source client record names in "Review clients".
  - Tech Lead check: the PR body says no build task starts before the Tech Lead approves this plan. The PR body records "Tech Lead 2026-12-07 via main session: plan approved". The PRD note for OQ-56 (a) still has to be added to `docs/prd.md` by the Tech Lead.
- [ ] #264 AIAD-346: Explicit answer language rule; language check in the eval set — check line.
  - Tech Lead check: `backend/src/aiad/audit/callback.py`. The `model_call` audit summary of an answer-node call at the tool limit used to be the fixed `LIMIT_NOTE`. It is now the last non-system message: the question, an audited tool result or an AI message. Agent-node calls already worked this way (REQ-055/056). Unaudited results stay out of the summary, and a test covers this.
- [ ] #267 AIAD-349: TeamOS database IDs are validated and checked in the connection test — check line.
  - Tech Lead check: the review could not confirm the substring "is a page" that `_is_page_answer` (`backend/src/aiad/connectors/teamos/connector.py:52`) matches against Notion's real 400 answer, because the test uses a synthetic body. If Notion words it differently, the Admin sees the generic "not a database that the integration can read" message instead. The result is still `ok: false` and still names the field, so the acceptance check holds. A Dev re-run of the AIAD-327 step 4 scenario would show which message appears.
- [ ] #275 AIAD-368: Access test per entity type of a source, with an explanation — check line.
  - Tech Lead check: PR size ≈886 changed lines (rule < 400); split point waived by Orchestrator decision 2026-12-08.
  - Tech Lead check: project/decisions/adr-007-sync-job-queue-and-outbox.md:11 still names test_connection() in the connector contract; code and docs/architecture.md now say check_access(). ADR is a Tech Lead path.
  - Tech Lead check: No Tech Lead merge path and no always-check path is changed.
- [ ] #277 Sprint 2 limits +30M (cap 110M, pause 108M, cut line 106M) — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/gate-2.md`, `project/project.yaml`
  - Tech Lead check: `project/project.yaml` (comment only) and `project/decisions/gate-2.md` (new decision-14 note) are always-check paths.
- [ ] #276 AIAD-396 to 399: Plan: TeamOS projects on Client 360 (AIAD-396 to 399) — check line.
  - Tech Lead check: AIAD-398 and AIAD-399 (sprint 3) will store free-text page sections and the names of client staff in `core.project`. Each of those PRs needs its own §9 PII inventory change.
- [ ] #284 AIAD-191: Client link suggestions screen with confirm and reject (part 1 of 2) — check line.
  - Tech Lead check (review round 3 of 4; the last review does not repeat it): the engineer removed the failure-path tests (404, 500 and the empty-state case) to stay under the 400-line aim. This review asks for the 404/409 and 500 tests back, so the PR can go slightly over 400 lines.
  - Tech Lead check (review round 3 of 4; the last review does not repeat it): REQ-017 "several records of one source to one client" works only through AI suggestions. No API links a record to an existing client by hand (carried from round 1).
- [ ] #287 AIAD-407, 408, 397 to 399: AIAD-407 filed; AIAD-397 to 399 moved to sprint 2; Client 360 Projects section (AIAD-408) — check line.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): confirm that the TeamOS card in the 1/3 column stays as a summary (finding 3).
- [ ] #288 AIAD-371: Lists the Notion databases and resolves a pasted link — check line.
  - Tech Lead check: these are the first Admin endpoints that return live Notion titles. REQ-057 (excluded pages) depends only on the reused `_is_excluded` / `_parent_excluded` walk (`connector.py:329-366`). I checked it. It fails closed and runs before any title is read.
- [ ] #289 AIAD-202: Data sources page with one card per source — check line.
  - Tech Lead check: the no-access wording for Admin-only routes (open point in the PR body).
- [ ] #292 AIAD-408: Client 360 Projects section and TeamOS summary card — check line.
  - Tech Lead check: axe does not run on Firefox for Client 360 (known workaround), although the acceptance criterion names Firefox.
- [ ] #294 AIAD-409 to 416: Follow-up items AIAD-409 to 416 — check line.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): AIAD-409 and AIAD-410 enter sprint 2 by planner decision (+≈1.1M, 92.3M of the 106M cut line). Two decisions stay open: AIAD-411 in sprint 2, and AIAD-416 option (a) or (b).
- [ ] #298 Sprint 2 limits +10M (cap 120M, pause 118M, cut line 116M) — check line and Tech Lead merge path.
  - Tech Lead merge paths changed: `project/decisions/gate-2.md`, `project/project.yaml`
  - Tech Lead check: `project/project.yaml:49`. Only the budget comment changes. `token_cap_usd` and `pause_at_percent` stay as they were. That is correct: the comment says the USD value is nominal and that the pause it names overrides the 80% default.
  - Tech Lead check: `project/decisions/gate-2.md:176`. A new "2026-12-08 (later)" note on decision 14, in the same form as the earlier notes.
- [ ] #304 AIAD-376: Import result line and Review clients page on Data sources — check line.
  - Tech Lead check: the REQ-030 criterion names the Review clients step as the link target, but the brief and this PR link to the Data sources page. Confirm that this meets REQ-030.
- [ ] #305 AIAD-378: Standard dashboards state with Try again on the Data sources page — check line.
  - Tech Lead check (review round 4 of 5; the last review does not repeat it): the full diff of #305 holds all of merge train c (#299 and #307 are risk:high, migrations 0042/0043). It is safe only if it merges after #307 in train order with the AIAD-293 checks.
- [ ] #313 AIAD-405: Link an unlinked record to a client on the client mapping screen — check line.
  - Tech Lead check (review round 1 of 2; the last review does not repeat it): AIAD-405 UI was built from the repo board PNGs without an Artifact tool read of `design.url`/`design.design_system_url`; please confirm that is acceptable.
- [ ] #318 AIAD-418 to 432: Follow-up items AIAD-418 to 432 (sprint 3) — check line.
  - Tech Lead check: `docs/plan.md:692` limits the standing authority of 2026-12-08 to "the rest of sprint 2". Line 710 and all 15 new items use it to put AIAD-418 to AIAD-432 into sprint 3. The impact is small: the items stay in `backlog` and the Tech Lead can move them. But sprint-3 scope is the Tech Lead's call.
  - Tech Lead check: AIAD-431 is `risk:medium`. Option (b) in it skips the coverage gate in `.claude/hooks/verify.sh`, which weakens a hook. The Tech Lead may want `risk:high`.
  - Tech Lead check: decision 2 (`docs/plan.md:700`) chose to store the display name from a Notion @-mention, which is personal data (REQ-077). The Tech Lead has not confirmed this yet; AIAD-427 asks about it.

### Every 5th of the other PRs (10)
- [ ] #140 AIAD-272: A failed sync run row when the connector setup fails — sample: where the failed run row is written.
- [ ] #152 AIAD-278, 281, 282, 287: Briefs for AIAD-278, 281, 282 and 287 — sample: the four briefs.
- [ ] #172 AIAD-175: `propose_widget` tool with interrupt — sample: the interrupt payload of `propose_widget`.
- [ ] #189 AIAD-298 to 300: Follow-up tasks AIAD-298 to 300 — sample: three follow-up items.
- [ ] #213 AIAD-313: App shell with sidebar, top bar, breadcrumbs and account menu — sample: the shell layout, the tenant switch and sign-out in the account menu.
- [ ] #223 AIAD-320: Chat page restyled from the AI application board — sample: the chat layout against board 09.
- [ ] #236 AIAD-336: Markdown images are blocked in chat answers — sample: the image block in the Markdown renderer.
- [ ] #269 AIAD-369: Dialog, stepper and toast components — sample: the dialog, stepper and toast components.
- [ ] #290 AIAD-407: The eval log shows the provider error type and the HTTP status — sample: the error line of a failed eval case.
- [ ] #309 AIAD-406: Rename and delete dialogs for an AIAD client on the client mapping screen — sample: the delete confirmation dialog.

## Notes
- **Rework this sprint (PRs reopened or follow-up fixes): 25 follow-up fix PRs, 1 replaced PR.** No merged PR was reopened. #303 (AIAD-373) was closed and replaced by #308, because a synthetic test value on its branch failed the secret scan. Follow-up fix PRs: #141 (freshness findings of #137), #144 (red build after #138 and #140), #160 (HubSpot connector not registered after #136), #163, #174 (critical CVEs that the new image scan found), #185 and #200 (gaps in the new merge rule), #202 (empty metric sources), #219 (settings checks outside dev), #234, #236 (Markdown images), #238 and #245 (flaky tests), #242 (widget states), #244 (audit of refused tool calls), #257 and #264 (Dev evaluation failures), #260, #262, #268, #290, #291, #296, #297, #300 (Data sources review findings). Open follow-ups: AIAD-400, AIAD-401, AIAD-417 and AIAD-418 to AIAD-433.
- **Merge checklist deviations (ADR-014).** The Tech Lead knows the first three from the sprint status. The others come from the PR data of this review.
  1. **#283 (AIAD-201, `risk:high`)** merged on 2026-12-08 on an APPROVE of a code-reviewer subagent. The only Bot review on the PR is REQUEST_CHANGES (round 1). The code was fixed and CI was green, but checklist condition 1 was not met. The Tech Lead accepted the merge on 2026-12-08 and asked for this record. Since then, only a Bot `claude` review counts.
  2. **#272 (AIAD-375)** merged on 2026-12-08 before CI finished on its last update commit. CI was green afterwards on that commit and on `development`.
  3. **#264 (AIAD-346)** reached `development` on 2026-12-07 15:22 UTC by a direct push, not by a PR merge. A `cd` into a worktree failed and the commands ran in the main checkout. The content was the approved head and the tracker move. There was no force push. `development` has no branch protection, so nothing stopped the push.
  4. **#197 (AIAD-301)** changed `.github/workflows/ci.yml`. An agent merged it on 2026-12-03 before the AIAD-306 rule was in force (see the check on #199).
  5. **#148 (AIAD-152, `risk:high`)** merged on 2026-12-02, 14 minutes after a Bot REQUEST_CHANGES. A fix commit followed the review, but the PR holds no review of the fix. **#137 (AIAD-156)** merged on 2026-12-01 with a Bot REQUEST_CHANGES open; AIAD-280 (#141) fixed the findings. Both merged before the checklist of AIAD-294 existed.
  6. Tech Lead merge path PRs that the Tech Lead merged in person while the last Bot review was REQUEST_CHANGES: #181, #199 and #277. #262 has no Bot review, because the review action does not review a change to its own workflow.
- **Incidents and blocks.**
  - **Repository visibility:** the repository was found public on 2026-12-07 and is still public on 2026-12-09. A commit on the branch ref of PR #250 holds two real Notion IDs (not credentials). The decision on the visibility is open with the Tech Lead. ADR-010 and ADR-014 assume a private repository.
  - **GitHub Actions billing:** on 2026-12-07 in the morning no CI job started, because of a billing block on the organisation.
  - **Secret scan:** from 2026-12-08 16:36 UTC to 2026-12-09 08:29 UTC the `secret-scan` job was red on every PR. gitleaks scans all remote branches, and the old AIAD-373 branch held a synthetic test value that looks like a secret. 11 approved PRs waited overnight. The Tech Lead closed #303 and deleted the branch. Agents cannot delete a remote branch.
  - **Dev deploy red, period 1:** 2026-12-07 08:57 to 15:01 UTC, 16 failed deploy jobs. PR #246 turned on the evaluation in the deploy script. The Dev evaluation scored 8 of 10 (two injection cases), and the `eval` tenant had no seed data. The new version ran on Dev each time; only the evaluation step failed. Fix: #257 (AIAD-343), #264 (AIAD-346) and the seed by IT Operations.
  - **Dev deploy red, period 2:** 2026-12-08 12:57 to 13:30 UTC, 2 failed deploy jobs. The prepaid credit of the AI provider was at 0, so every evaluation case failed. IT Operations added credit. #290 (AIAD-407) now prints the provider error type and status.
  - **CI hangs:** on 2026-12-08 the `e2e-stack` job hung three times in the apt step of the browser install (AIAD-430, sprint 3).
- **Decisions that the main session took under the standing authority of 2026-12-08** (Tech Lead: finish the last 14 tasks without waiting). Please confirm or change them:
  - AIAD-399: a Notion user mention in the Team table Name cell is stored as its display name (AIAD-427 asks about the real table format).
  - AIAD-398: `aiad_ai` can read the project texts (overview, success criteria, business value) through `curated.v_client_360_teamos`.
  - AIAD-373: the secret field uses `autocomplete="new-password"`, not `off` (AIAD-423).
  - AIAD-376: the "Review clients" link of REQ-030 goes to the Data sources page (AIAD-426).
  - 11 of the last 14 task PRs are over 400 changed lines (#299, #302, #304, #305, #307, #308, #309, #311, #312, #313, #315). The main session accepted each as one PR.
  - The follow-up items AIAD-418 to AIAD-432 carry the label `sprint-3`. Sprint 3 scope is the Tech Lead's decision.
  - AIAD-141 has no sprint label after the close of sprint 2.
- **Open Tech Lead questions in the tracker:** AIAD-426 (link target of the Admin empty state), AIAD-427 (real format of the TeamOS Team table), AIAD-431 (verify hook and the backend test database), AIAD-423 (connect dialog details). AIAD-432: the Tech Lead queued the full TeamOS backfill on Dev on 2026-12-09; the result check is open.
- **Tech Lead interventions logged in `docs/metrics.md`: 4 Sprint 2 rows before this review**, all on the token limits. This review adds 10 rows for the main Sprint 2 decisions (2026-12-01 to 2026-12-09). It also adds the Sprint 2 DORA, PR size and token rows.
- **Budget:** the Sprint 2 limits changed four times: cap 60M → 80M (2026-12-07), pause 64M → 78M (2026-12-07), cap 110M and then cap 120M (2026-12-08). Sprint 2 was at ≈84.0M when the tracker closed it (2026-12-09 09:40 UTC), about 70% of 120M and 140% of the first 60M cap. With this review the count is ≈84.6M. The count starts at 2026-12-01 00:00 UTC, so it includes ≈3.5M of Sprint 1 closing work from the morning of 2026-12-01. Subagents used ≈75.3M, main sessions ≈9.3M. Sprint 3 keeps 60M with the pause at 48M.
- **PR size:** 172 PRs, median 396.5 changed lines, 84 PRs over 400 lines (Sprint 1: median 265, 41 of 110). The large PRs are mostly features with tests and screenshot specs, and planning PRs.
- **Deploys:** Dev (`deploy-dev.yml`): 174 runs after 2026-12-01 12:13 UTC. The `deploy` job ran 124 times: 106 successful and 18 failed (the two red periods above). 50 runs had no deploy: 42 were gate-only, 7 stopped at the image scan on 2026-12-02 (critical CVEs, fixed by #174) and 1 failed at the gate. Staging: 0 deploys. The 5 scheduled `promote-staging` runs did the plan step only. No Staging stack exists yet (Tech Lead, 2026-12-07).
- **Carry to Sprint 3:** 67 items carry `sprint-3`. Not in a sprint: AIAD-141 (parked), AIAD-289 (HubSpot records into `core`), AIAD-400 and AIAD-401 (bugs). Sprint 3 starts on the Tech Lead's signal.
- **Housekeeping:** 19 remote branches exist, 9 of them train branches (`train/…`) and the others mostly merged task branches. The Tech Lead deletes them, because agents cannot. Dependabot shows 5 open alerts, none high: `fast-uri` in `scripts/package-lock.json` (medium; a Tech Lead merge path) and `minimatch` in `frontend/package-lock.json` (low).
