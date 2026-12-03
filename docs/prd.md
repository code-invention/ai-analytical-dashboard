# PRD: AI Powered Analytical Dashboard (AIAD)

- **Owner:** Orges Avdiu (AI Engineer, delivery lead, Tech Lead)
- **Source:** "AI Powered Analytical Dashboard - AIAD.pdf", translated into this template on 2026-11-04, with the Tech Lead's decisions of 2026-11-04
- **Tenant change (2026-11-10):** The Tech Lead decided on 2026-11-10 that futurebrains is its own tenant, separate from Code Invention. AIAD now has three tenants: Code Invention, EW-Tec and futurebrains. Code Invention goes first; EW-Tec and futurebrains follow. This changes sections 1, 2, 3, 6, 7, 9, 10 and Appendix A.2. The Tech Lead's answers of 2026-11-10: no change request, no written agreements from EW-Tec or futurebrains, the lawful basis for per-person data is confirmed, futurebrains has its own source accounts, and Code Invention starts with MOCO, Jira and TeamOS (HubSpot later). Further answers of 2026-11-10 change sections 5, 7 and 10: no GDPR paperwork and no DPA with the AI provider, and the v1 acceptance scope (Gate 4 on Code Invention with MOCO, Jira and TeamOS).
- **AI provider change (2026-11-16):** The Tech Lead decided on 2026-11-16 to use OpenAI EU projects (data and inference residency Europe) instead of the standard OpenAI API. This applies to every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). It changes sections 5, 7 (including the risk table) and 8 (diagram) (ADR-005 amendment).
- **Management MOCO scope 2026-11-30:** Management decided on 2026-11-30 (input through the Tech Lead) to narrow the MOCO sync to users (names, teams, roles), absences and time entries. AIAD does not sync employments, clients and companies, contacts, projects, tasks, planning, deals and offers, invoices, planned billing, expenses and purchases, or internal cost rates for now. The connector code of these areas stays; a per-tenant MOCO area config switches them off. "Off" is only the current state: the project needs all MOCO data later. Switching an area off stops the fetch and deletes no stored record. Utilization, budget burn, revenue, revenue forecast, project margin and unbilled hours are deferred until the scope widens. The AI agent may look up MOCO contact details live; a live lookup is not a sync, and AIAD stores nothing from it. A question on data that is on hold gets the answer "no data yet". The Tech Lead's answers of 2026-11-30 (OQ-45 to OQ-50) apply. This changes goal G2, section 2 (personas), sections 4.3, 4.5, 6 and 10, and Appendices A and B. No change request: the change narrows the scope and drops no requirement (`docs/requirements.md`, REQ-003, REQ-086).
- **Status:** Draft. This PRD changes when management makes decisions. Items marked **TBD** are open. Items marked **default** are proposed answers that the team uses until management changes them.

## 1. Problem and goals

### Problem
The management of Code Invention, EW-Tec and futurebrains must collect reports from many tools: MOCO, Jira, TeamOS (Notion) and HubSpot. No single place shows live KPIs. Managers cannot ask the data questions in plain language.

### Product
AIAD is an internal web app. It syncs data from MOCO, Jira, TeamOS, HubSpot and uploaded files into one central Postgres data model. Extended sources (Claude, GitHub) can follow on the same connector contract. AIAD links the data across systems per client and project. It shows the data as dashboards. An AI chat answers questions from approved metric definitions. The AI can propose new or changed dashboard widgets. A widget appears only after the user approves the preview. Access uses Microsoft login. The database enforces access, and the system writes an audit log. Each company is a separate tenant (three in v1), so the design can become a client product later.

### Goals
- **G1. Unify company data:** one model for clients, projects, people and teams.
- **G2. See profitability and capacity:** revenue, budget burn, margin and utilization per person and team. **Partly deferred (Management MOCO scope 2026-11-30):** revenue, budget burn, margin and utilization wait until the MOCO scope widens. Hours and billable ratio per person and team stay.
- **G3. Ask in plain language:** sourced answers, charts and tables in seconds.
- **G4. Let AI build the dashboard, with approval:** nothing changes without the user's OK.
- **G5. Trust the numbers:** management-approved metrics. The app shows the query and the data freshness.
- **G6. Protect data and stay product-ready:** database-enforced access, an audit log, and a separate tenant per company from day one.

## 2. Users / personas

A **tenant** is one company: Code Invention, EW-Tec or futurebrains. Each user belongs to a tenant. Roles inside a tenant come from Microsoft Entra ID groups.

| Persona | Entra group (per tenant) | Status in v1 | Access |
| --- | --- | --- | --- |
| Management user | AIAD Management | **Active** | Sees all business data of its own company (including margin and internal cost rates, which are deferred with the Management MOCO scope 2026-11-30) and no data of the other companies. Uses the AI chat, approves AI widgets, builds and shares dashboards within management, uploads files. |
| Admin | AIAD Admin | **Active** | Configuration only: connectors, Jira project selection, client and project mapping, the TeamOS excluded-pages list, sync status, AI usage and audit log. **No extra business-data access**: data access comes only from the Management role. |
| Employee | — | Designed, **not active** (V2) | Will see only their own records ("My overview", V2) |
| Team lead | — | Designed, **not active** | Own team (TBD when activated) |
| Client | — | Designed, **not active** | Own projects (product phase) |

Initial assignment: Orges Avdiu is Admin in the Code Invention and EW-Tec tenants and Management in Code Invention only. The Admin and Management users of the futurebrains tenant are **TBD**. Management (the COO) approves metric definitions.

### Stakeholders

| Role | Name | Responsibilities | Commitment |
| --- | --- | --- | --- |
| AI Engineer and Tech Lead | Orges Avdiu | Builds, deploys and maintains everything; owns the PRD; as Tech Lead approves gates, merges release PRs and PRs that change a Tech Lead merge path, and approves the production deploy | 100% |
| IT Operations & Security Admin | Eshref Shala | Server, HTTPS, subdomains, Entra setup, security review | ~20% (proposed) |
| Team Lead | Xhelal Jashari | Supervision, sprint reviews, hosting and go-live approval; technical contact | ~10% (proposed) |
| COO | Mendim Mustafa | Requirements, metric approval, UAT | Reviews |
| CEO / Sponsor | Nick Neubert | Vision, priorities, final acceptance | Reviews |

## 3. Scope (in) and out of scope

### In scope (v1)
- Three tenants: Code Invention, EW-Tec and futurebrains. Each tenant has its own connectors, credentials, data, users and Entra groups. Row-level security isolates each tenant from the others.
- **Rollout order:** Code Invention comes first, with only the sources where real data access is available. EW-Tec and futurebrains follow after that. EW-Tec and futurebrains have the same rules: their own contact for UAT and metric approval (named before their onboarding), and their own list of connected sources. They need no written agreement and no signed sign-off document (Tech Lead decision, 2026-11-10). Their onboarding has no fixed date.
- Connectors for MOCO, Jira, TeamOS and HubSpot with a 24-month backfill and incremental sync (feature 4.1, 4.2).
- CSV/XLSX uploads for tools that AIAD cannot connect to (feature 4.9).
- One canonical data model, a cross-system client and project registry, and approved metric definitions (feature 4.3).
- A knowledge index with hybrid semantic search (feature 4.4).
- Dashboards: three prebuilt dashboards, personal dashboards and a Client 360 page (feature 4.5).
- An AI assistant that answers questions and proposes widgets for approval (feature 4.6, 4.7).
- Microsoft Entra ID login, roles, row-level security and an audit log (feature 4.10).
- Admin area, sync status, production deployment and documentation (feature 4.11).

### Decided after Sprint 1
- Extended sources on the same connector contract: Claude usage and cost, GitHub activity (feature 4.8).

### Out of scope
These items are excluded unless a change request adds them:
- Writing data back to MOCO, Jira or Notion.
- Connectors other than MOCO, Jira, TeamOS, HubSpot, Claude and GitHub (for example Microsoft 365 or banks). Other data comes in only through uploads.
- Employee access and the "My overview" page (V2). Activation of the team lead or client roles.
- Weekly summaries, alerts, finance data and bank data.
- Teams or other chat interfaces. The CI Assistant never accesses AIAD data.
- AI memory across sessions. Dedicated AI tracing tools such as Langfuse (optional after v1).
- Per-user logins to MOCO, Jira or Notion (planned for the product phase).
- Self-service tenant onboarding and billing. The delivery team sets up Code Invention, EW-Tec and futurebrains manually.
- Mobile layouts, pivot tables, PDF export and penetration testing.

### Not decided yet
- Offers and resource planning data.
- Jira story points and cycle-time detail.
- Which TeamOS pages the knowledge index includes.
- History beyond 24 months.

## 4. Features (one section each: description, priority Must/Should/Could)

**Priority rule.** The team never cuts a **Must** feature. If time runs short, the team cuts the other features from the bottom of this order:
AI-created widgets (Should) → extended sources, Claude and GitHub (Could) → webhooks (Could; polling covers sync until then).
So webhooks are cut first. A cut needs a change request (section 9). The cut feature's acceptance criterion then moves to "Deferred" (section 10).

### 4.1 Source connectors, backfill and polling (MOCO, Jira, TeamOS, HubSpot)
- **Priority:** Must
- **Sprint:** 1
- **Description:** Custom-code connectors keep MOCO, Jira, TeamOS and HubSpot data current for each tenant. KPIs come from MOCO, Jira, HubSpot and uploads. TeamOS gives client context and knowledge, not metrics.
- **Details:**
  - All connectors use one standard connector contract.
  - Initial backfill of in-scope data for 24 months. The backfill can resume after an interruption.
  - Hourly polling for incremental updates. A nightly reconciliation removes records that the source deleted.
  - Per-connector settings select which projects, spaces and fields sync, with filters. Users choose which Jira projects AIAD includes.
  - Connectors respect each source's rate limits (MOCO: about 120 requests per 2 minutes). They read the remaining-request headers, back off on HTTP 429 and slow down instead of failing. The request budget is tracked per tenant and source.
  - Backfills run on a low-priority job lane. Incremental syncs run on a high-priority lane. Workers rotate between tenants.
  - Each connector uses a dedicated read-only service account (see section 6).
  - No full replication: the data inventory (section 6) decides per entity and field whether data is stored, indexed or fetched live.
  - A sync run log feeds an in-app status indicator.
- **Deliverables:** connectors, polling jobs, connector documentation.

### 4.2 Webhooks
- **Priority:** Could (first item to cut; polling covers sync until webhooks are ready)
- **Sprint:** 3
- **Description:** Webhooks become the main incremental update path.
- **Details:** AIAD verifies the webhook signature or secret. Then it fetches the current record from the source. Webhooks write jobs to a Postgres job table. Polling stays as a backup.
- **Deliverables:** webhook endpoints and jobs.

### 4.3 Data model, client and project registry, and metrics
- **Priority:** Must
- **Sprint:** 1
- **Description:** One canonical Postgres model, so the dashboards and the AI always use the same numbers.
- **Details:**
  - Canonical entities: client, project, person, team, time entry, budget, invoice, planned billing, deal, issue, sprint, document chunk, uploaded dataset. The model stores only what KPIs, trends, cross-tool links and access rules need.
  - **Management MOCO scope 2026-11-30:** the budget, invoice and planned billing entities, and MOCO clients and projects as full records, are deferred. A MOCO time entry keeps only the project and task ID and name. The mapping screen shows each distinct MOCO project from time entries (ID and name only), and an Admin links it to an AIAD project. AIAD stores no MOCO client; the client comes from the AIAD registry link.
  - Every table has `tenant_id`.
  - No master system: each source stays authoritative for its own data. Each client and project gets an AIAD record that links its MOCO, Jira, TeamOS and HubSpot counterparts (many-to-many). The AI suggests links, and an Admin confirms them on a mapping screen.
  - People are linked across Entra ID, MOCO and Jira by company email, with manual overrides.
  - Management approves the metric definitions. The app exposes them as read-only curated views.
  - Database schemas: `raw` (source payloads), `core` (canonical entities and links), `curated` (read-only views), `app` (dashboards, widgets).
- **Draft metric definitions** (management approval is due by the end of Sprint 1). **Management MOCO scope 2026-11-30:** utilization, budget burn, revenue, revenue forecast, project margin and unbilled hours are deferred until the MOCO scope widens. Billable ratio, pipeline and delivery health stay.

  | Metric | Definition |
  | --- | --- |
  | Utilization (deferred) | Booked ÷ available hours (contract hours minus absences) |
  | Billable ratio | Billable ÷ booked hours |
  | Budget burn (deferred) | Booked hours or value ÷ budget |
  | Revenue (deferred) | Invoiced amounts in the period (MOCO) |
  | Revenue forecast (deferred) | Planned billing (MOCO) |
  | Project margin (deferred) | (Revenue − hours × internal cost rate) ÷ revenue |
  | Unbilled hours (deferred) | Billable hours not yet invoiced |
  | Pipeline (HubSpot) | Open deal value by stage and expected close date |
  | Delivery health (Jira) | Share of overdue issues; sprint completion; open bugs (count and age) |

- **Deliverables:** schema, link table with mapping screen, approved metrics, data model documentation.

### 4.4 Knowledge index and semantic search
- **Priority:** Must for TeamOS pages (the AI answers need it). Could for Jira issue text (stretch goal in Sprint 1). MOCO time entry descriptions come later.
- **Sprint:** 1 (index), 2 (agent tool)
- **Description:** Numbers go through SQL. Text goes through semantic search. The agent uses one or both for each question.
- **Details:**
  - AIAD's own pgvector index (proposed) of TeamOS pages and Jira issue descriptions and comments. Chunks carry client, project, source and date tags.
  - Hybrid retrieval: vector similarity plus Postgres full-text search, filtered by client, source and date. Add reranking if results are noisy.
  - Embeddings also suggest client and project links across systems and resolve names like "Acme" in questions.
  - Every sync updates the index and removes deleted content.
- **Deliverables:** chunking and embedding pipeline, hybrid search tool for the agent, index documentation.

### 4.5 Dashboards and visualization
- **Priority:** Must
- **Sprint:** 1 (core widget renderer, UX layout), 2 (prebuilt dashboards, filters, drill-down, Client 360)
- **Description:** HubSpot-style dashboards built on one JSON widget format (see section 8).
- **Details:**
  - KPI tiles, line charts, bar charts, and tables with sort, filter, group, pagination and CSV export.
  - Drag-and-resize grid. Global date and client filters. Drill-down to records and to Client 360.
  - Prebuilt dashboards: Management Overview, Client 360, Capacity & Delivery.
  - Personal dashboards that a user can share within management.
  - Widgets stay live. Each KPI widget has a configurable comparison period and target.
  - Client 360 links one client's MOCO, Jira, TeamOS and HubSpot data. **Management MOCO scope 2026-11-30:** the MOCO part is hours per person from time entries, through the time entry project link on the mapping screen.
  - **Management MOCO scope 2026-11-30:** the deferred metrics (section 4.3) do not show on the prebuilt dashboards for now. The per-person and per-team data are hours and billable ratio. The "project at risk" rules on budget burn and margin are deferred; the Jira rules stay.
  - The Management Overview KPIs, the Client 360 content and the "project at risk" rule use the defaults in Appendix B.
- **Deliverables:** dashboard UI and renderer, three prebuilt dashboards, Client 360 page.

### 4.6 AI assistant: answers
- **Priority:** Must
- **Sprint:** 2
- **Description:** A chat panel that answers questions from the data.
- **Details:**
  - LangGraph agent. It uses metric tools first, then read-only SQL on curated views, semantic search over text sources, live lookups for detail that AIAD does not store (section 6), and client resolution.
  - Agent tools: `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`, `propose_widget`, `apply_widget` (after approval only), and live lookups per source.
  - SQL is read-only on curated views, with a 10-second timeout and a 5,000-row cap.
  - TeamOS content and uploaded content are data, never instructions.
  - Answers come as text, charts or tables. Each answer shows the metric used, the data freshness and the query. The agent says so when it is not sure.
  - Per-session context with saved history. The LangGraph Postgres checkpointer keeps chat sessions and pending approvals across restarts. Answers stream through server-sent events.
  - AI provider: **OpenAI** (final). The model layer stays provider-agnostic.
  - An automated evaluation set of about 50 questions runs on every deploy.
- **Deliverables:** chat panel and agent, evaluation suite.

### 4.7 AI-created widgets with approval
- **Priority:** Should
- **Sprint:** 2
- **Description:** The AI creates or edits dashboard widgets. The user sees a preview. AIAD applies the change only after the user approves it.
- **Details:** The agent writes to the `app` schema only after approval. Prebuilt and AI-made widgets use the same validated JSON spec and the same renderer in the chat and on the dashboard.
- **Deliverables:** widget preview and approval flow.

### 4.8 Extended sources: Claude and GitHub
- **Priority:** Could. The Tech Lead decides after Sprint 1 whether they come in v1.
- **Sprint:** 2 (if confirmed)
- **Description:** Claude (usage and cost) and GitHub (repositories, pull requests, commits) plug into the same connector contract as feature 4.1.
- **Deliverables:** Claude and GitHub connectors.

### 4.9 File uploads
- **Priority:** Must
- **Sprint:** 3
- **Description:** Management users upload CSV/XLSX files (about 20 MB) for tools that AIAD cannot connect to, for example EW-Tec tools that EW-Tec does not share.
- **Details:** The AI proposes a column mapping, and the user confirms it. A re-upload replaces the dataset. Uploaded data is usable in dashboards and AI answers.
- **Deliverables:** upload flow.

### 4.10 Access control and audit
- **Priority:** Must
- **Sprint:** 1 (login, roles, row-level security), 2 (audit log)
- **Description:** Microsoft Entra ID login, database-enforced access and a full audit log.
- **Details:**
  - Roles come from Entra groups per tenant: AIAD Management and AIAD Admin (section 2). The employee, team lead and client roles are designed but not active.
  - Management sees everything within its own company. Admin gives configuration access only, never extra business data.
  - Postgres row-level security. AI queries run under the user's role.
  - Salaries and personal details are excluded.
  - The audit log records every question, tool call and query, with tokens, cost and duration per step. Retention: 12 months.
- **Deliverables:** login and roles, security policies, audit log.

### 4.11 Admin area, deployment and documentation
- **Priority:** Must
- **Sprint:** 3
- **Description:** Admin screens, production deployment and handover documentation.
- **Details:**
  - Admin screens for connectors, mappings, metrics and the TeamOS excluded-pages list.
  - Sync overview with status and errors per connector.
  - AI usage tracking (from the audit log).
  - Daily backups.
  - Production deployment with a security review of the endpoint.
  - Technical, operations and user documentation.
- **Deliverables:** production deployment, admin area, documentation.

## 5. Non-functional requirements (security, performance, availability, accessibility, data/GDPR)

### Security
- Login through Microsoft Entra ID, handled by FastAPI as backend-for-frontend. Tokens stay on the server. The browser gets an httpOnly session cookie.
- Each database transaction sets the user (`SET LOCAL`), so row-level security applies to every query, including AI queries.
- Tenant isolation: row-level security keeps every query inside one tenant.
- The AI database role is read-only on curated views. The AI writes to the `app` schema only after user approval.
- Source content and uploaded content are data, never instructions (prompt-injection protection).
- Webhooks verify a signature or secret before AIAD processes them.
- Service accounts are dedicated and read-only, with access to in-scope data only.
- Dev, Staging and Production all sit behind the same Entra login.
- The production endpoint gets a security review before go-live. Penetration testing is out of scope.

### Performance
- The three prebuilt dashboards load in under 2 seconds.
- AI answers take typically 15 seconds or less, 30 seconds maximum.
- The system supports up to 50 concurrent users.
- Data volumes fit a single Postgres instance per environment.

### Availability and freshness
- Availability: 99% during business hours (Monday to Friday, 08:00–18:00 CET). No on-call.
- Recovery: RPO 24 hours (daily backups). RTO 1 business day.
- Freshness: 5 minutes or less for sources with webhooks. 1 hour or less for sources on polling. Nightly reconciliation for deleted records.

### Accessibility
- WCAG 2.1 AA: text contrast of at least 4.5:1, information never shown by color alone (chart series also use labels or patterns), every function usable by keyboard with a visible focus, accessible names for inputs, buttons and charts, and a usable layout at 200% text size. WCAG 1.4.10 Reflow is an exception; the minimum width is 1280 px (ADR-015).

### Data / GDPR
- **Real data from the start** (Tech Lead decision, 2026-11-04). AIAD uses the same MOCO, Jira and TeamOS data that the existing n8n workflows already use. This applies in Dev, Staging and Production. `data_rules.client_data_allowed: true`. The Architecture phase records this decision as an ADR.
- Selected data only: in-scope MOCO data, the Jira projects that users select, and the TeamOS pages shared with the integration. The "never store" rules apply in every environment.
- Synthetic seed data is allowed at the start if real API access is not ready yet. The team replaces it with real data immediately.
- Automated tests and test fixtures use synthetic data only. Real data never goes into the repository, tickets, logs or AI agent prompts.
- Data minimization: store only what dashboards, trends, cross-tool links or access rules need. Index text that people search. Fetch everything else live. Never store personal or HR data that no metric needs (data inventory in section 6).
- Never stored: IBAN, credit number, home address, birthday, absence type, salaries, Jira worklogs, the TAL Jira project, excluded TeamOS pages (including HR pages), and HubSpot contact details beyond name and company.
- Absences are stored only as "absent".
- Internal cost rates are visible to management only.
- Raw source payloads are kept only for stored entities.
- Audit log retention: 12 months.
- **EU data residency:** all environments and backups are hosted in the EU (section 7, Hosting). AI calls use OpenAI EU projects through the EU endpoint (Tech Lead decision, 2026-11-16; ADR-005 amendment; it replaces the Gate 2 decision of 2026-11-10 for the standard OpenAI API). Calls are stateless (`store=false`), and the API does not train on AIAD data. Model inputs are processed in the EU. This project produces no DPA with the AI provider (Tech Lead decision, 2026-11-10). Azure OpenAI in an EU region is the fallback by configuration (ADR-005). Real data that a delivery agent sees under the Tech Lead's per-task permission goes to Anthropic through Claude Code, also outside the EU (ADR-008 amendment; Tech Lead decision, 2026-11-12).

### Usability and language
- Desktop browsers only.
- English interface. The AI replies in the user's language.

### AI quality and observability
- The AI answers at least 90% of the test questions correctly.
- The evaluation set (about 50 questions) runs on every deploy.
- The audit log tracks tokens, cost and duration per step, shown in an admin view.
- Per-tenant monthly AI token and cost caps, and a fair share of the AI provider's limit across tenants. Admins set the cap values.

## 6. Integrations and data sources

### Sources and access

| Source | Data role | Background sync | Live lookups in chat (v1) | Later (product phase) |
| --- | --- | --- | --- | --- |
| MOCO | Users, absences and hours from time entries (metrics). Budgets, invoices and planned billing are deferred (Management MOCO scope 2026-11-30) | API key of a new, dedicated AIAD MOCO user with read access to in-scope data only (not the admin-level key that n8n uses). A per-tenant MOCO area config switches the excluded areas off | Time entry descriptions and contact details: MCP through the AIAD user's one-time login, if the login holds unattended (check in Sprint 1); otherwise the read-only API | Per-user login |
| Jira | Issues, sprints (delivery metrics) | API with a Jira service account | Rovo MCP server with the service-account key | Per-user login |
| TeamOS (Notion) | Client context and knowledge (no metrics) | API with the existing Notion integration token | API with the integration token (sees only pages shared with the integration) | Per-user MCP login |
| HubSpot | Companies, deals (pipeline metrics) | API with a HubSpot private app token | API with the private app token (HubSpot's MCP server needs a personal login) | Per-user MCP login |
| File uploads | CSV/XLSX for unconnected tools | Upload by management users | — | — |
| Claude (if confirmed after Sprint 1) | Usage and cost | Same connector contract; access by Sprint 2 | — | — |
| GitHub (if confirmed after Sprint 1) | Repositories, pull requests, commits | Same connector contract; access by Sprint 2 | — | Installable GitHub App |
| Microsoft Entra ID | Login, roles, people matching by company email | App registration and Entra groups from IT Operations | — | — |
| OpenAI | AI model for the agent and embeddings | EU project per environment, EU endpoint, stateless calls (`store=false`) (ADR-005 amendment, 2026-11-16) | — | — |

Each company (Code Invention, EW-Tec, futurebrains) connects its own accounts as a separate tenant. futurebrains has its own source accounts. Code Invention connects first: MOCO, Jira and TeamOS now, HubSpot when access exists. EW-Tec and futurebrains connect their sources at their onboarding.

### Sync mechanism
- Initial backfill (24 months, resumable), then incremental updates.
- Hourly polling in v1. Webhooks become the main incremental path when feature 4.2 ships. A nightly reconciliation removes deleted records.
- Worker container with APScheduler for polling. Webhooks write jobs to a Postgres table. dlt loads data into the `raw` layer (proposed).

### Data inventory (MOCO, Jira, TeamOS, HubSpot)

| Source | Store in Postgres | Index for search | Fetch live | Never store |
| --- | --- | --- | --- | --- |
| MOCO | **Now (Management MOCO scope 2026-11-30):** users (MOCO user ID, name, email, team, role, active), time entries (date, hours, billable, person, project ID and name, task ID and name), absences as "absent". **Later, when the scope widens:** employment contracts (target hours), projects, tasks, clients, invoices, planned billing, internal cost rates (management only) | — | Time entry descriptions, contact details (not synced and not stored; the agent looks them up live) | IBAN, credit number, home address, birthday, absence type, salaries |
| Jira | Projects selected by users, issues (key, type, status, priority, assignee, dates, sprint, epic), sprints, status-change timestamps, user IDs for matching | Issue summaries and descriptions (stretch goal) | Comments, attachments, full history, linked issues | TAL project, worklogs |
| TeamOS | Projects database (name, client, status, team and roles), client page properties | Client pages, process and knowledge pages | Latest version of a specific page | Pages on the excluded list (including HR pages) |
| HubSpot | Companies, deals (pipeline, stage, amount, close date, owner), deal-to-company links, owners | — | Contacts, notes, emails and activity history | Contact personal details beyond name and company |

### Source facts
- Jira does not log hours. All hours come from MOCO.
- MOCO holds no salaries. Margin uses internal cost rates (management only). Margin is deferred with the Management MOCO scope 2026-11-30.
- A MOCO area that is switched off is not fetched. AIAD deletes no record that it stored for that area before (Tech Lead, 2026-11-30).
- MOCO, Jira, TeamOS and HubSpot are equal sources. Each stays authoritative for its own data.
- Each company's API quota is shared with its other tools, including the n8n workflows.

## 7. Constraints (hosting, tech, client policies, deadlines)

### Hosting
**Completed by IT Operations (Eshref Shala), 2026-11-09.** IP addresses, host names and credentials stay out of this PRD, because the repository and the AI agents read it. They live in the IT Operations runbook.

Starting point from the source PRD: containers on the CI servers behind the existing nginx reverse proxy with HTTPS (confirmed by the CTO). AIAD uses its own database, separate from the CI Assistant's database. IT Operations gave AIAD its own VM and its own reverse proxy instead, so AIAD shares no server, proxy or database with other applications.

- **Server and location:** AIAD runs on its own virtual machine on a Code Invention dedicated server in a German data centre (EU). The VM runs Ubuntu Server 22.04 LTS and hosts nothing but AIAD. Only HTTPS (ports 80 and 443) and SSH are open to the internet. Over SSH, only the deploy user can log in from outside, with its restricted deploy key; administrators log in from the office network only, and repeated failed logins are banned. Production stays on this VM with Dev and Staging. It moves to its own VM before go-live only if the IT Operations memory review shows that the VM is tight (ADR-010; Tech Lead, 2026-11-12). IT Operations upgrades the OS to a newer LTS release before 22.04's standard support ends in April 2027.

- **Container management:** Docker Engine with Docker Compose. No Portainer. Each environment is a Compose stack in its own folder on the VM (`/opt/stacks/aiad-<env>`) with its `compose.yaml` and `.env`. IT Operations manages these files: the devops-engineer provides `deploy/compose.yaml` and `deploy/.env.example` (names only, no values) in the repository, and IT Operations copies them to the server and fills in the values. The Compose file follows these rules:
  - Services: `web` (static frontend), `api` (FastAPI), `worker` and `db` (PostgreSQL 16 + pgvector).
  - No service publishes a port. HTTPS ends at an nginx reverse proxy on the VM (nginx-proxy with automatic Let's Encrypt certificates). `web` joins the proxy's Docker network, sets `VIRTUAL_HOST` and `LETSENCRYPT_HOST` to its subdomain, listens on port 80 and passes `/api` to `api` internally.
  - `db` sits only on an internal network with no internet access. No database or admin UI is exposed.
  - Images come from `ghcr.io/code-invention/ai-analytical-dashboard`. The Compose file holds no secrets; they come from the environment's `.env`.
  - Every service has `restart: unless-stopped` and CPU and memory limits.
  - `GET /health` through `web` returns HTTP 200 when the app is up.

- **Environments:** Dev and Staging are ready before Sprint 1. Production is set up on the shared VM before Gate 4 (ADR-011, ADR-010). All three use the same setup, each with its own folder, database, environment file and deploy key. All environments hold real data (section 5), so Dev and Staging get the same hardening as Production.

  | Environment | Compose stack | Deploys from | Network access |
  | --- | --- | --- | --- |
  | Production | `aiad-prod` | Manual run of `deploy-prod.yml` (`workflow_dispatch`) by the Tech Lead, after Gate 4 (ADR-010) | Public HTTPS |
  | Staging | `aiad-staging` | `main`, every working day at 05:00 UTC, plus manual runs (`promote-staging.yml`, ADR-011) | Office network and company VPN only |
  | Dev | `aiad-dev` | `development`, on every merge (`deploy-dev.yml`, ADR-011) | Office network and company VPN only |

  All environments sit behind the Entra login (section 5). When webhooks (feature 4.2) ship, their paths open publicly in Staging and Production only, and they verify a signature or secret.

- **Subdomains:**
  - Production: `https://aiad.code-invention.com`
  - Staging: `https://aiad-staging.code-invention.com`
  - Dev: `https://aiad-dev.code-invention.com`

  The DNS records point straight at the VM, without a CDN proxy in between. The reverse proxy accepts uploads up to 25 MB and keeps streamed answers (server-sent events) open for up to 300 seconds. The API sends `X-Accel-Buffering: no` on its streams.

- **Deploy access:**
  - **Build:** GitHub-hosted runners build the images and push them to `ghcr.io` with the workflow's `GITHUB_TOKEN`. Each image is tagged with the commit SHA and the environment name. `deploy-dev.yml` builds on each push to `development`. `promote-staging.yml` builds from `main` and records the digest of each image (ADR-011, ADR-014).
  - **Deploy (target: Dev and Staging after AIAD-111, Production after AIAD-214 and AIAD-216):** the workflow connects to the VM over SSH as the deploy user. Each environment has its own key in a GitHub repository secret: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING` or `AIAD_DEPLOY_KEY_PROD`. `AIAD_HOST` and `AIAD_KNOWN_HOSTS` hold the host and its host key (ADR-009). On the server, each key runs only the reviewed deploy script for its environment (ADR-010). The Dev and Staging command is `deploy <sha>`, and the script pulls that image tag. The Production command is `deploy <sha> <web-digest> <api-digest>`, and the script pulls by image digest. The script runs the health check and the evaluation on the VM, because Dev and Staging are not reachable from GitHub-hosted runners (ADR-011). The Production workflow checks the public URL with an inline health check (ADR-014). A key cannot open a shell or run anything else. The Production key can only redeploy Production.
  - **Registry:** the server pulls images with a read-only `ghcr.io` token stored for the deploy user.
  - **Free GitHub plan:** branch protection and CODEOWNERS are not enforced on this private repository. The VM is therefore protected on the server side (restricted deploy keys, and Compose and environment files that only IT Operations changes), and write access to the repository is limited to the Tech Lead's account `orges-ci`, with agents on a restricted token (target, ADR-014; set-up in AIAD-99). Production deploys run by hand only, through `deploy-prod.yml` (`workflow_dispatch`). Pushes to `main` never deploy Production (ADR-010).
  - The template's Portainer webhook steps (`deploy-dev.yml`, `promote-staging.yml`) and the `PORTAINER_*` secrets are not used.

- **Resources:** the VM has 4 vCPU, 16 GB RAM and a 150 GB SSD. Production starts with limits of 2 vCPU and 6 GB RAM. Dev and Staging get 1 vCPU and 4 GB each (ADR-011). IT Operations reviews the sizing after the Sprint 1 backfill.

- **Backups:**
  - Production: a nightly encrypted dump of the database and the upload volume, copied to off-site backup storage in the EU. Retention: 14 daily and 8 weekly copies. This meets RPO 24 hours and RTO 1 business day (section 5).
  - The existing nightly VM-level backup also covers the VM.
  - A restore test runs before go-live and then monthly.
  - Dev and Staging have no database backups. Their data is re-synced from the sources.

- **Operations:** automatic OS security updates; SSH for administrators from the office network only (keys only before go-live) and for the deploy user only with its restricted key; banning of repeated failed logins; container log rotation; an uptime check on each environment's `/health`; alerts to IT Operations for disk space, container restarts and failed syncs. No on-call (section 5).

### Tech stack

| Layer | Choice |
| --- | --- |
| Frontend | React + TypeScript built with Vite (static files, no Node server); React Router or TanStack Router, TanStack Query, shadcn/ui (Tailwind), ECharts, TanStack Table, react-grid-layout |
| Backend and AI | Python, FastAPI, Pydantic, SQLAlchemy + Alembic; LangGraph with the Postgres checkpointer; server-sent events for streamed answers |
| Login | Microsoft Entra ID through FastAPI (backend-for-frontend), httpOnly session cookie, `SET LOCAL` per transaction for row-level security |
| Sync | Worker container with APScheduler; webhook jobs in a Postgres table; dlt for the raw layer (proposed) |
| Database | PostgreSQL 16 + pgvector with row-level security; schemas `raw`, `core`, `curated`, `app` |
| Event transport | Postgres-backed queue in v1 (see Appendix A) |
| AI provider | OpenAI (final), EU projects with the EU endpoint and `store=false` (ADR-005 amendment, 2026-11-16); Azure OpenAI EU as fallback by configuration (ADR-005); provider-agnostic model layer |
| AI observability | Built into the audit log; self-hosted Langfuse optional after v1 |
| Hosting | Own EU VM with Docker Compose and an nginx reverse proxy (nginx-proxy); images on `ghcr.io`; deploys over SSH from GitHub Actions with a restricted deploy key (see Hosting above) |

### Client policies
- AIAD never writes data back to MOCO, Jira or Notion.
- Connectors use dedicated read-only service accounts, not existing admin keys.
- The CI Assistant never accesses AIAD data.
- The development team uses only Claude (see `docs/ai-usage-policy.md`). The product itself uses OpenAI at runtime. These are separate.
- Changes to scope, timeline or priorities need a change request (section 9). Adding the EW-Tec or futurebrains tenant needs no change request (Tech Lead decision, 2026-11-10). Cuts still follow section 9 unless the Tech Lead decides otherwise.

### Delivery process
- The AI agents open pull requests with a restricted token of the Tech Lead's account `orges-ci` (target, ADR-014; set-up in AIAD-99; no bot account). GitHub does not let a PR author approve their own PR, so the merge checklist in the `code-host` skill is the approval. Agents merge PRs of every risk label into `development` when the checklist is all green (ADR-014, amended 2026-12-02 and 2026-12-03). The Tech Lead (Orges Avdiu) merges release PRs into `main` and every PR that changes a Tech Lead merge path.
- GitHub Free does not enforce branch protection, required CI checks or CODEOWNERS on this private repository. These compensating controls apply instead (ADR-010, ADR-014):
  - Write access is limited to the Tech Lead's account `orges-ci`. Agents use a restricted token without Actions write or the Workflows, Administration, Secrets or Environments permission (target, ADR-014; set-up in AIAD-99).
  - Only the Tech Lead merges release PRs into `main` and PRs that change a Tech Lead merge path. Agents never do.
  - CI runs on every pull request. GitHub does not block a merge on it, so the merge checklist requires green CI on the exact PR head before each merge.
  - The code reviewer examines each change to an always-check path (`.github/`, `scripts/`, `deploy/`, the Dockerfiles and more) with extra care and names it in the review. The Tech Lead reads these reviews in the sprint review, after the merge. The Tech Lead pushes workflow changes when the agent token cannot (ADR-010, ADR-014).
- Production deploys are manual. The Tech Lead starts `deploy-prod.yml` by hand (`workflow_dispatch`) after Gate 4. The workflow runs an actor guard that checks the actor, the ref, the Gate 4 file and the SHA. GitHub does not enforce environment reviewers on Free (ADR-010). The guard separates the Tech Lead from agents only after the restricted agent token is in place (ADR-010, AIAD-99).
- Before the production deploy, Gate 4 includes the Team Lead's (Xhelal Jashari) go-live approval.

### Deadlines
- Start: around 2026-11-10. Go-live: mid to late December 2026. Both dates are indicative.

### Dependencies (management and IT Operations)
- Hosting approval, server resources and the hosting details in this section (IT Operations).
- Entra groups (AIAD Management, AIAD Admin per tenant) and the app registration (IT Operations).
- AIAD service users in MOCO, Jira and HubSpot for each company (IT Operations).
- An Atlassian admin enables token login for the Rovo MCP server.
- A MOCO admin switches on MOCO's AI/MCP feature as read-only.
- API access to MOCO, Jira, Notion and HubSpot for each company. Code Invention: MOCO, Jira and Notion from Sprint 1; HubSpot when access exists. EW-Tec and futurebrains: before their onboarding.
- An OpenAI EU project and key for each environment: Dev and Staging before Sprint 1, because embeddings start in Sprint 1; Production before Gate 4 (AIAD-216). (Changed 2026-11-16 from the standard API; ADR-005 amendment.)
- The management question set in Sprint 1, and metric approval by the end of Sprint 1.
- Accurate source data. Sprint reviews, UAT and timely decisions.

### Assumptions
- Data volumes fit a single Postgres instance per environment.
- Up to 50 concurrent users.
- EW-Tec and futurebrains data from tools that they do not share comes in through file uploads.

### Risks and mitigations

| # | Risk | Mitigation |
| --- | --- | --- |
| 1 | Single developer, tight timeline | Fixed priority order with cuts from the bottom; polling before webhooks |
| 2 | Wrong AI answers | Metric tools first, approved definitions, visible query, refusal when unsure, test set on every deploy |
| 3 | Inconsistent data across sources | AIAD client and project registry that links all four sources, confirmed links, visible sync status |
| 4 | Sensitive data exposure | Row-level security, read-only AI role, excluded fields, audit log, endpoint review, OpenAI EU projects with `store=false` and no training on AIAD data (ADR-005 amendment, 2026-11-16), Entra login on every environment |
| 5 | Open decisions | Provider-agnostic design; defaults in Appendix B until management decides |
| 6 | Source rate limits shared with the company's other tools (including n8n) | Rate-limit-aware connectors, backfills on a low-priority lane, freshness shown in the app |

## 8. Designs / links

- **Source document:** "AI Powered Analytical Dashboard - AIAD.pdf" (15 pages).
- **UX designs:** none yet. The UX layout is a Sprint 1 task.

### Architecture (data flows one way: sources → sync → database → API → web app)

```mermaid
flowchart TB
  subgraph SRC[Sources]
    MOCO["MOCO<br/>users, absences, time entries"]
    JIRA["Jira<br/>issues, sprints"]
    TOS["TeamOS (Notion)<br/>client pages, docs"]
    HS["HubSpot + uploads<br/>deals, CSV / XLSX"]
  end
  SYNC["Sync workers (Python)<br/>selected data only, polling + webhooks, 24-month backfill"]
  subgraph DB["PostgreSQL 16 + pgvector (row-level security, tenant_id, knowledge index)"]
    RAW["raw<br/>source payloads"] --> CORE["core<br/>canonical + links"] --> CUR["curated<br/>read-only views"]
    APPS["app<br/>dashboards, widgets"]
  end
  subgraph API["Backend API (FastAPI, Python)"]
    WAPI["Dashboard & widget API<br/>specs, approvals, audit log"]
    AGENT["LangGraph agent<br/>metrics, SQL, search, live lookups"]
  end
  AIP["OpenAI<br/>EU project, store=false"]
  WEB["Web app (React + TypeScript, Vite)<br/>dashboards + chat with preview → approve"]
  ENTRA["Microsoft Entra ID<br/>company accounts, roles"]

  MOCO & JIRA & TOS & HS --> SYNC --> RAW
  CUR -- read-only queries --> AGENT
  APPS <--> WAPI
  AGENT --> AIP
  WEB -- HTTPS --> API
  ENTRA -- login --> WEB
```

The AI agent reads only the curated views and the knowledge index, plus live lookups for detail that AIAD does not store. It writes to the `app` schema only after a user approves a proposal.

### Widget spec
Every widget, prebuilt or AI-made, is one validated JSON document. The same component renders it in the chat and on the dashboard:

```json
{"type": "bar", "title": "Utilization per team, last month",
 "query": {"metric": "utilization", "dimensions": ["team"], "time_range": "last_month"},
 "options": {"unit": "percent"}, "layout": {"w": 6, "h": 4}}
```

## 9. Budget and timeline (project cost estimate)

### Budget
- Internal project. There is no delivery price and no project cost estimate.
- AI delivery guardrail: `token_cap_usd: 500` (API-equivalent usage of the Claude agents, paused at 80%) in `project/project.yaml`. This is a usage limit, not a cost. The Tech Lead reviews it after Sprint 1.
- Product AI usage: per-tenant caps in the admin area (section 5).
- Team commitment: see the stakeholders table in section 2.

### Timeline
Gates 1–3 (Scope, Architecture, Plan) pass before build work starts. The dates are flexible. Three sprints of 10 working days each follow, from around 2026-11-10.

| Sprint | Goal | Content |
| --- | --- | --- |
| 1 | Architecture and foundation | Architecture, repository, data model and row-level security; Microsoft login and roles; MOCO, Jira, TeamOS and HubSpot connectors with backfill (Code Invention: MOCO, Jira and TeamOS first, HubSpot when access exists); tenants for Code Invention, EW-Tec and futurebrains (Code Invention first); data inventory; client and project registry linking all sources, people linked across Entra ID, MOCO and Jira; curated views and the core widget renderer; knowledge index for TeamOS (Jira text as a stretch goal); draft metric definitions; UX layout |
| 2 | AI chat | LangGraph agent and chat panel with SQL, semantic search and live lookups; widget preview and approval; audit log; prebuilt dashboards, filters, drill-down and Client 360; Claude and GitHub connectors if confirmed after Sprint 1 |
| 3 | Extended features, UAT and handover | File uploads; webhooks; sync status and admin screens; onboarding of EW-Tec and futurebrains when their contacts are named (no fixed date); evaluation against management's questions; bug fixing; production deployment with security review; UAT, documentation and handover |

### Change management
Changes to scope, timeline or priorities go through a change request. The change request contains a description, the impact (scope, timeline) and the risks. The Team Lead and the lead developer approve it before work starts. Adding the EW-Tec or futurebrains tenant needs no change request (Tech Lead decision, 2026-11-10). Cuts still follow this section (section 4, priority rule), unless the Tech Lead decides otherwise.

### Governance and communication
- Two-week sprints with daily stand-ups.
- Sprint reviews with a demo for Nick Neubert and Mendim Mustafa.
- Technical contact: Xhelal Jashari. Delivery lead and Tech Lead: Orges Avdiu.
- Urgent same-day questions go by email.

## 10. Success metrics

The project is complete when all of these are true for all three tenants: Code Invention, EW-Tec and futurebrains. Code Invention meets them first. EW-Tec and futurebrains meet them when they follow (section 3, rollout order). Each criterion carries the priority of its feature. **Must** criteria always apply. A **Should** or **Could** criterion applies only if its feature ships. If a change request cuts the feature, the criterion moves to "Deferred".

**v1 acceptance scope (Tech Lead decision, 2026-11-10):** Gate 4 is judged on Code Invention only, with MOCO, Jira and TeamOS. Criteria 2 and 4 need HubSpot; they apply to HubSpot when HubSpot access exists. EW-Tec and futurebrains are checked at their onboarding (REQ-085). No requirement is dropped.

**Management MOCO scope 2026-11-30:** criterion 2 applies to the MOCO areas that are switched on (users, absences and time entries). In criterion 4, the MOCO part of Client 360 is the time entries, linked through the time entry project on the mapping screen. In criterion 5, the per-person and per-team data are hours and billable ratio; utilization is deferred. In criterion 6, a test question on data that is on hold has the expected answer "no data yet". No requirement is dropped.

1. **[Must]** AIAD runs in production behind HTTPS. Management sees all data of its own company and no data of the other companies.
2. **[Must]** MOCO, Jira, TeamOS and HubSpot sync with 24 months of history within the freshness targets in section 5.
3. **[Could]** Claude and GitHub data sync through the same connector contract.
4. **[Must]** Client 360 links a client's MOCO, Jira, TeamOS and HubSpot data.
5. **[Must]** The three prebuilt dashboards load in under 2 seconds and show per-person and per-team data.
6. **[Must]** The AI answers at least 90% of the test questions correctly, typically within 15 seconds (30 seconds maximum). Each answer shows the metric, the freshness and the query.
7. **[Should]** AI-created widgets appear on the dashboard only after approval.
8. **[Must]** Uploaded files can be mapped and used in dashboards and AI answers.
9. **[Must]** Test users for future roles cannot reach data outside their scope. Admin users without the Management role cannot see business data.
10. **[Must]** The audit log records all AI activity.
11. **[Must]** The documentation is complete, and management signs off.

## Appendix A: Technical notes

### A.1 Event design (proposed)
Every change is recorded as a standard event. Workers react to the events.

```json
{"event_id": "7f3c…", "tenant_id": "code-invention", "source": "moco",
 "entity": "time_entry", "entity_id": "123456", "action": "updated",
 "occurred_at": "2026-11-03T10:42:00Z", "schema_version": 1}
```

- **Envelope:** the same fields for every source. `event_id` makes duplicates harmless. `tenant_id` is the partition key.
- **Outbox:** one internal publish function writes the events, in the same transaction as the data change.
- **Transport:** a Postgres-backed queue in v1, with shared queues per event type, not per tenant.
- **Later:** switch to a Kafka-compatible broker (for example Redpanda or a managed EU service) when the first external clients onboard, when sustained traffic exceeds about 100 events per second, or when bulk imports visibly delay other tenants. Only the transport behind the publish function changes.

### A.2 Multi-tenant setup
- **Three tenants in v1:** Code Invention, EW-Tec and futurebrains, each with its own connectors, credentials, data, users and Entra groups. Code Invention goes first; EW-Tec and futurebrains follow. Row-level security keeps every query inside one tenant.
- **Fair job queue:** jobs carry tenant and priority. Backfills run on a low-priority lane. Webhooks and incremental syncs run on a high-priority lane. Workers rotate between tenants.
- **Rate-limit-aware connectors:** a request budget per tenant and source, based on the APIs' remaining-request headers.
- **Per-tenant AI budgets:** monthly token and cost caps per tenant from the audit log, and a fair share of the AI provider's limit.
- **Per-tenant MOCO area config (Management MOCO scope 2026-11-30):** each tenant has a list of MOCO areas, each "on" or "off". By default, only users, absences and time entries are on. The delivery team changes the config with the `aiad moco-areas` CLI, through a reviewed change, after a Management decision. Switching an area off stops the fetch and deletes no stored record. The code of every area stays.
- **Installable connector apps (product phase):** GitHub App, Atlassian OAuth app, Notion public integration and HubSpot public app, so each client installs AIAD in a few clicks, gets its own quota and can revoke access.

## Appendix B: Open questions from management

The team uses the **default** answers until management changes them. A change to a default is a normal backlog change, not a change request.

| # | Question | Answer or default |
| --- | --- | --- |
| Q1 | **KPIs:** Which 3–5 decisions must the dashboard support? Which KPIs must the Management Overview show? | **Default.** Decisions: staffing and capacity, projects that lose money, unbilled work, pipeline vs. capacity. KPIs: all metrics in feature 4.3 (revenue, revenue forecast, project margin, utilization, billable ratio, budget burn, unbilled hours, pipeline, delivery health). **Management MOCO scope 2026-11-30:** for now, billable ratio, pipeline and delivery health; the other six metrics are deferred. |
| Q2 | **Views:** How are KPIs compared? Do they have targets? What is the default level of detail? | Depends on the KPI. Must be customizable (comparison period and target per KPI widget). |
| Q3 | **Client 360 and risk:** What does Client 360 show for one client? When is a project "at risk"? | **Default.** Client 360: revenue and forecast, margin, budget burn per project, hours per person, open deals, Jira delivery health, a TeamOS client page summary, and links to the source records. A project is at risk if any one is true: budget burn ≥ 90%; burn more than 15 percentage points ahead of elapsed time; margin below target; more than 20% of issues overdue; sprint completion below 70%. All thresholds are configurable. **Management MOCO scope 2026-11-30:** for now, Client 360 shows hours per person, open deals, Jira delivery health, the TeamOS client page summary and links to the source records. The revenue, forecast, margin and budget burn parts and the budget burn and margin risk rules are deferred. |
| Q4 | **Employees:** What may employees see on "My overview"? | V2 (out of scope for v1). |
| Q5 | **MOCO:** Which MOCO data is in scope? What counts as revenue? May internal cost rates be used for margin? | Revenue = invoiced amount. Forecast = planned billing. Margin uses internal cost rates (management only). **Management MOCO scope 2026-11-30:** in scope now are users (names, teams, roles), absences and time entries. Revenue, forecast and margin are deferred until the scope widens. A question on this data gets the answer "no data yet". |
| Q6 | **Jira:** Which Jira projects are in scope (TAL excluded)? Which delivery signals matter? | The user selects the Jira projects. **Default** signals: overdue issues, sprint completion, open bugs (count and age). Story points and cycle time stay deferred. |
| Q7 | **All sources:** Is there MOCO, Jira or TeamOS data that must never appear in AIAD? | **Default.** The "Never store" column in section 6 is the rule. HR pages are on the TeamOS excluded list. Admins maintain that list. |
