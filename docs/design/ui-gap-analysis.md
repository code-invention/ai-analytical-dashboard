# UI gap analysis: design boards versus the app (2026-12-04)

**Origin:** Tech Lead, 2026-12-04: "sprint 2 is nearly finished and our page still looks like a wireframe … we should have data, design, complete pages and dashboards".
**Author:** planner. **Plan:** `docs/plan.md` §13. **Tasks:** AIAD-313 to AIAD-327.

## Sources

- UI boards: `design.url` in `project/project.yaml`, artifact "Code Invention UI Design System" (canvas of 14 boards, created 2026-11-16). The page summary of the artifact is empty, because the boards render at run time. Read the board files with the Artifact tool, `action: "read"`, `path: "project/<Board>.dc.html"`.
- Design system: `design.design_system_url`, artifact "Code Invention" (`project/README.md`, `project/tokens.json`, `project/components/<Name>/README.md`).
- App: `origin/development` at `015a9e6` (code read, no Dev screenshots: Dev is VPN-only).

## Main finding

The boards are **company templates**, not AIAD screens. They define the app shell (board 04 "App shell anatomy", board 07 "Navigation Patterns"), the component library and states (boards 05, 06) and four layout templates: **A · SaaS dashboard** and **E · Project & task management** (board 08), **B · AI application** (board 09), **C · Admin platform** and **D · Document management** (board 10). The placeholders (`[Product]`, `[Customer A]`) are meant to be replaced with product data.

Sprint 2 applied only the tokens (AIAD-279: colours, fonts, radius, focus ring). No task built the shell, the components or the page layouts from the templates, and the AIAD-279 screenshot check was waived. So every page uses the right colours but has the structure of the walking skeleton.

Mapping of AIAD pages to frames:

| AIAD page | Board frame to match |
| --- | --- |
| App shell (all pages) | 04 "App shell anatomy", 07 "SIDEBAR · 256 · LIGHT", "TOP BAR · 56" |
| Home | 08 A (header, cards) + 08 E (activity list); no AIAD-specific frame |
| Management Overview | 08 A · SaaS dashboard |
| Dashboards list | 08 A header + 07 "TABS · UNDERLINE" + entity cards (Card README) |
| Dashboard detail and grid | 08 A (header, range control, chart and table cards) + 10 C (filter chips) |
| Widgets (KPI, chart, table) | 08 A stat cards, "Revenue" chart, "Recent transactions" table |
| Chat | 09 B · AI application |
| Metrics | 10 C · Admin platform (table, status badges) |
| Clients list (new) | 10 C · Admin platform |
| Client 360 | 08 A (header, stat row, 2/3 + 1/3, table); Projects section: `docs/design/client360-projects.md` (Tech Lead 2026-12-08) |
| Empty, loading, error | 06 "Loading", "Empty", "Error"; EmptyState, Skeleton, Alert READMEs |

Board 11 (Responsive) shows a rail at 1024 px, a drawer at 768 px and bottom tabs below 640 px. ADR-015 sets a 1280 px minimum and makes WCAG 1.4.10 Reflow an exception, so the tasks build the desktop layout only.

## Page by page

| Area | Boards show | App has today (`015a9e6`) | Task |
| --- | --- | --- | --- |
| App shell, nav, header | 256 px sidebar: product mark, workspace (tenant) switch, nav with 20 px Lucide icons, current item in brand-subtle with `aria-current`; user block at the bottom. 56 px top bar: breadcrumbs left; search, notifications and account menu right. Content max 1440 px, padding 32, page header with title, meta and actions. | One horizontal header (`__root.tsx`): app name, five text links (Dashboards is a plain `<a>`), freshness indicator, tenant select and a Sign out button on the right. Content with `px-6 py-8`, no width cap, no page header component, no breadcrumbs, no icons. | AIAD-313 |
| Shared components | Button (6 variants, 3 sizes, loading), Card (stat, entity, interactive), Badge (status dot + word, tag, count), Tabs, segmented control, EmptyState, error state with retry, Skeleton (1.4 s pulse), Alert, Menu. | `Button` with two variants. Each page builds its own boxes; loading is the text "Loading…"; errors are one `role="alert"` line; empty states are one sentence. | AIAD-314 |
| Home | No AIAD frame. Template A and E patterns: header with meta, summary cards, lists with "View all", relative times. | "Welcome to AIAD", one intro line and the walking-skeleton database check. | AIAD-326 |
| Management Overview | Template A: header with "updated just now" and the 30d/90d/12m control; 4 stat cards (value, delta, sub line); chart 2/3 + breakdown 1/3; table card. | The prebuilt dashboard in JSON order: eight widgets in widget frames with eight arrow buttons each; KPI is a bare number with "Target: x (above target)". Pipeline (HubSpot) has no source data on Dev; the Deals KPI is hidden when the HubSpot connector is not enabled. Delivery health (Jira) is hidden when the Jira connector is not enabled (`docs/plan.md` §13). | AIAD-325 (layout), AIAD-322 (frame), AIAD-323 (widgets), AIAD-327 (data) |
| Dashboards list | Page header with a primary action, underline tabs with counts, entity cards, empty state with action. | Title input + "Create" button inline, two plain lists "Mine" and "Shared" of links, "View only" as small text. | AIAD-317 |
| Dashboard detail and grid | Page header (title, meta, actions), segmented range control, filter chips, cards with a quiet header; tables with mono uppercase headers, status badges, right-aligned mono numbers; charts with legend on top and muted mono axes. | Title, two outline buttons (Add widget, Share), an "Ask AI" link, a filter form with date inputs and a client UUID text field, widget frames with eight arrow buttons always visible; ECharts defaults with token colours. | AIAD-322, AIAD-323; AIAD-300 (client select) after AIAD-322 |
| Chat | Conversation sidebar with "New conversation" and groups (Today, Last 7 days); header; user prompt bubble; AI output labelled "AI-generated" with the sparkle icon; result cards; sources as numbered chips; prompt input with suggestions, character count, send/stop; progress steps; disclaimer line. | Session list as plain buttons; messages as flat grey (user) and white (assistant) boxes; answer text with `whitespace-pre-wrap`, so Markdown shows as raw text ("- item", "**bold**", tables as pipes); sources as a plain list; textarea + button. | AIAD-320, AIAD-324; AIAD-299 and AIAD-177 after them |
| Metrics | Admin template C: header with count meta, filter chips, compact table with status badges, selection, pagination. | Plain heading, list of metrics and a detail block with buttons. | AIAD-319 |
| Client 360 | Template A applied to one client: header with name and source badges, stat row, 2/3 + 1/3, table cards; per-source empty state. | Stack of plain boxes per section; "no linked record" as text. No UI path leads to Client 360 (only the URL). | AIAD-318, AIAD-321 (Clients list + nav); AIAD-305 after them |
| Empty, loading, error states | Skeletons shaped like the content; empty state = icon tile, title, one sentence, one or two actions in a dashed box; error = error tokens, what happened, next step, Retry. | Text "Loading…", one-line errors without retry, one-sentence empty texts. Widgets show "No data" text. | AIAD-314 (components), adopted by every page task |
| Responsive | Rail, drawer, bottom tabs. | 1280 px minimum. | Not built (ADR-015) |
| Admin screens | Template C and D (users, settings, documents). | No admin UI (API only). | Sprint 3 (AIAD-202, AIAD-206); not in this re-plan |

## Data on Dev

The pages look empty on Dev partly because no real sync has filled the tables yet. Findings from the code (2026-12-04):

| Check | Result | Task |
| --- | --- | --- |
| Credentials on Dev | MOCO key and Notion token stored on 2026-12-01 (`hasCredentials: true`). | none |
| Connector enable route | `PUT /api/admin/connectors/{source}` exists now. | none |
| Test endpoint (was 501) | Fixed: the API has the connector factories. | none |
| First backfill | Nothing queues it automatically. An Admin must `POST /api/admin/connectors/{source}/sync`; it waits for the quiet hours. Incremental polls start only after a successful backfill. | AIAD-327 (Tech Lead) |
| TeamOS config | The sync refuses to start without `clientsDatabaseId`, and reads the client only as a relation. The real TeamOS has no clients database; the client is plain text or a tag in the project rows. So `core.client` stays empty and Client 360 has no clients. | AIAD-316 |
| MOCO areas | Default on: users, absences, time entries (no config row needed). | AIAD-327 step 3 (check only) |
| Visibility | Dev is VPN-only; agents cannot see whether a sync ran. The deploy summary has no data status; the worker can crash-loop while the deploy reports `ok`. | AIAD-315 |
| Client 360 hours | Needs a confirmed link between a TeamOS client/project and the MOCO time-entry project (REQ-017); there is no mapping screen yet, only the admin API. | AIAD-327 step 6 |
| Deals, Delivery health | Deals needs HubSpot access; none on Dev. Until the HubSpot connector is enabled, the Deals widgets and parts are hidden (same rule as Jira, Tech Lead decision 2026-12-04, relayed by the Orchestrator). Code Invention has no Jira token, so Delivery health is hidden when the Jira connector is not enabled (`docs/plan.md` §13). | Deals: hidden (AIAD-318, AIAD-325); they show after HubSpot access (AIAD-102). Delivery health: hidden (AIAD-318, AIAD-325) |

Synthetic data is never mixed into the real tenant. A separate synthetic demo tenant on Dev is possible with the existing `aiad seed-synthetic` command; that is an open question for the Tech Lead (`docs/plan.md` §13).
