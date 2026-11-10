# Requirement traceability (phase 1)

85 requirements, 0 with gaps. Required at this phase: nothing yet (IDs only).

| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | gate-1 | — | — | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | gate-1 | — | — | ok |
| REQ-003 | Sync MOCO hours, budgets, invoices and planned billing | gate-1 | — | — | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | gate-1 | — | — | ok |
| REQ-005 | Sync TeamOS project and client page properties | gate-1 | — | — | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | gate-1 | — | — | ok |
| REQ-007 | Backfill 24 months of history with resume | gate-1 | — | — | ok |
| REQ-008 | Poll sources hourly for incremental updates | gate-1 | — | — | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | gate-1 | — | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | gate-1 | — | — | ok |
| REQ-011 | Respect source rate limits per tenant and source | gate-1 | — | — | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | gate-1 | — | — | ok |
| REQ-013 | Show sync status and data freshness in the app | gate-1 | — | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | gate-1 | — | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | gate-1 | — | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | gate-1 | — | — | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | gate-1 | — | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | gate-1 | — | — | ok |
| REQ-019 | Expose approved metrics as read-only curated views | gate-1 | — | — | ok |
| REQ-020 | Record management approval of metric definitions | gate-1 | — | — | ok |
| REQ-021 | Index TeamOS pages for semantic search | gate-1 | — | — | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | gate-1 | — | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | gate-1 | — | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | gate-1 | — | — | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | gate-1 | — | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | gate-1 | — | — | ok |
| REQ-027 | Filter dashboards by date range and client | gate-1 | — | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | gate-1 | — | — | ok |
| REQ-029 | View the Management Overview dashboard | gate-1 | — | — | ok |
| REQ-030 | View the Client 360 page | gate-1 | — | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | gate-1 | — | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | gate-1 | — | — | ok |
| REQ-033 | Create personal dashboards and share them within management | gate-1 | — | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | gate-1 | — | — | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | gate-1 | — | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | gate-1 | — | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | gate-1 | — | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | gate-1 | — | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | gate-1 | — | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | gate-1 | — | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | gate-1 | — | — | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | gate-1 | — | — | ok |
| REQ-043 | Apply AI widgets only after user approval | gate-1 | — | — | ok |
| REQ-044 | Sync Claude usage and cost data | gate-1 | — | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | gate-1 | — | — | ok |
| REQ-046 | Upload CSV and XLSX files | gate-1 | — | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | gate-1 | — | — | ok |
| REQ-048 | Replace a dataset by uploading it again | gate-1 | — | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | gate-1 | — | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | gate-1 | — | — | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | gate-1 | — | — | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | gate-1 | — | — | ok |
| REQ-053 | Restrict the Admin role to configuration only | gate-1 | — | — | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | gate-1 | — | — | ok |
| REQ-055 | Record all AI activity in the audit log | gate-1 | — | — | ok |
| REQ-056 | Review the audit log as an Admin | gate-1 | — | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | gate-1 | — | — | ok |
| REQ-058 | View the sync overview with errors per connector | gate-1 | — | — | ok |
| REQ-059 | Track AI usage per tenant | gate-1 | — | — | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | gate-1 | — | — | ok |
| REQ-061 | Back up production daily and test restores | gate-1 | — | — | ok |
| REQ-062 | Report application health at /health | gate-1 | — | — | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | gate-1 | — | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | gate-1 | — | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | gate-1 | — | — | ok |
| REQ-066 | Isolate tenants with row-level security | gate-1 | — | — | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | gate-1 | — | — | ok |
| REQ-068 | Protect sessions and the network endpoints | gate-1 | — | — | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | gate-1 | — | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | gate-1 | — | — | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | gate-1 | — | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | gate-1 | — | — | ok |
| REQ-073 | Support 50 concurrent users | gate-1 | — | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | gate-1 | — | — | ok |
| REQ-075 | Keep data fresh within the targets | gate-1 | — | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | gate-1 | — | — | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | gate-1 | — | — | ok |
| REQ-078 | Control real data outside production | gate-1 | — | — | ok |
| REQ-079 | Keep all data and AI processing in the EU | gate-1 | — | — | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | gate-1 | — | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | gate-1 | — | — | ok |
| REQ-082 | Retain the audit log for 12 months | gate-1 | — | — | ok |
| REQ-083 | Support desktop browsers with an English interface | gate-1 | — | — | ok |
| REQ-084 | Isolate environments on the shared VM | gate-1 | — | — | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | gate-1 | — | — | ok |

No references to unknown requirements.
