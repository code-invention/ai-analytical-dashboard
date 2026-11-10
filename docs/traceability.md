# Requirement traceability (phase 2)

85 requirements, 0 with gaps. Required at this phase: design.

| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | adr-001-application-stack, adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | adr-009-app-secrets-on-the-vm, architecture | — | — | ok |
| REQ-003 | Sync MOCO hours, budgets, invoices and planned billing | architecture | — | — | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | architecture | — | — | ok |
| REQ-005 | Sync TeamOS project and client page properties | architecture | — | — | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | architecture | — | — | ok |
| REQ-007 | Backfill 24 months of history with resume | architecture | — | — | ok |
| REQ-008 | Poll sources hourly for incremental updates | architecture | — | — | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | architecture | — | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | architecture | — | — | ok |
| REQ-011 | Respect source rate limits per tenant and source | architecture | — | — | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | architecture | — | — | ok |
| REQ-013 | Show sync status and data freshness in the app | architecture | — | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | architecture | — | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | architecture | — | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | architecture | — | — | ok |
| REQ-019 | Expose approved metrics as read-only curated views | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-020 | Record management approval of metric definitions | architecture | — | — | ok |
| REQ-021 | Index TeamOS pages for semantic search | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | architecture | — | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | architecture | — | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | adr-001-application-stack, architecture | — | — | ok |
| REQ-027 | Filter dashboards by date range and client | architecture | — | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | adr-001-application-stack, architecture | — | — | ok |
| REQ-029 | View the Management Overview dashboard | architecture | — | — | ok |
| REQ-030 | View the Client 360 page | architecture | — | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | architecture | — | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | architecture | — | — | ok |
| REQ-033 | Create personal dashboards and share them within management | architecture | — | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | adr-001-application-stack, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | architecture | — | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | adr-001-application-stack, adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | architecture | — | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | adr-001-application-stack, architecture | — | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | — | — | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-043 | Apply AI widgets only after user approval | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-044 | Sync Claude usage and cost data | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-046 | Upload CSV and XLSX files | architecture | — | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-048 | Replace a dataset by uploading it again | architecture | — | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | adr-001-application-stack, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | adr-004-authentication-and-authorization, adr-008-real-data-outside-production, architecture | — | — | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-053 | Restrict the Admin role to configuration only | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-055 | Record all AI activity in the audit log | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-056 | Review the audit log as an Admin | architecture | — | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | architecture | — | — | ok |
| REQ-058 | View the sync overview with errors per connector | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-059 | Track AI usage per tenant | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-061 | Back up production daily and test restores | architecture | — | — | ok |
| REQ-062 | Report application health at /health | adr-002-hosting-and-environment-isolation, adr-011-environments-and-deploy-flow, architecture | — | — | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | adr-002-hosting-and-environment-isolation, adr-010-production-deploy-and-protection-on-github-free, adr-011-environments-and-deploy-flow +1 | — | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | architecture | — | — | ok |
| REQ-066 | Isolate tenants with row-level security | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | adr-003-data-store-and-multi-tenancy, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-068 | Protect sessions and the network endpoints | adr-002-hosting-and-environment-isolation, adr-004-authentication-and-authorization, adr-010-production-deploy-and-protection-on-github-free +1 | — | — | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | adr-009-app-secrets-on-the-vm, architecture | — | — | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-073 | Support 50 concurrent users | architecture | — | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | adr-002-hosting-and-environment-isolation, architecture | — | — | ok |
| REQ-075 | Keep data fresh within the targets | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | adr-003-data-store-and-multi-tenancy, adr-007-sync-job-queue-and-outbox, adr-008-real-data-outside-production +1 | — | — | ok |
| REQ-078 | Control real data outside production | adr-008-real-data-outside-production, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-079 | Store data in the EU and keep the AI provider switchable | adr-002-hosting-and-environment-isolation, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | — | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-082 | Retain the audit log for 12 months | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-083 | Support desktop browsers with an English interface | adr-001-application-stack, architecture | — | — | ok |
| REQ-084 | Isolate environments on the shared VM | adr-002-hosting-and-environment-isolation, adr-009-app-secrets-on-the-vm, adr-010-production-deploy-and-protection-on-github-free +2 | — | — | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, adr-007-sync-job-queue-and-outbox +2 | — | — | ok |

No references to unknown requirements.
