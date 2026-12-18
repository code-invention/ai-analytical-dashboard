---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended: 2026-12-18 (widgets on an AI query; area and donut charts, AIAD-521)
---
# ADR-012: One validated widget spec, server-side query execution, ECharts renderer

## Context
PRD 4.5, 4.7 and section 8 require every widget, prebuilt or AI-made, to be one validated JSON document that the same component renders on the dashboard and in the chat. Widgets stay live. Tables need sort, filter, group, paging and CSV export. Charts must meet WCAG 2.1 AA (no information by colour alone). Prebuilt dashboards load in under 2 seconds. Requirements served: REQ-024 to REQ-034, REQ-042, REQ-043, REQ-049, REQ-071, REQ-076.

## Decision
- **Spec:** a versioned JSON Schema (`spec_version`), generated from one Pydantic model, with `type` (`kpi`, `line`, `bar`, `table`), `title`, `query` (`metric` or `dataset`, `dimensions`, `filters`, `time_range`, `compare_to`, `target`), `options` and `layout`. The spec never contains SQL. The API validates every save; the frontend validates with the same schema (generated types).
- **Execution:** `POST /api/query` compiles a spec query into SQL on `curated` views only (allowlisted metrics, dimensions and filters), runs it under the user's RLS context, and returns rows plus freshness and metric version. One request per dashboard batch keeps the load under 2 s; responses carry an ETag keyed by tenant, spec and the last sync time.
- **Renderer:** one React `WidgetRenderer` for dashboard and chat. ECharts for charts with the `aria` option and decal patterns, plus a "show as table" alternative. TanStack Table for tables; server-side CSV export with formula escaping.
- **Layout:** react-grid-layout with added keyboard move and resize controls.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Own spec + ECharts (chosen, PRD)** | One contract for AI and humans; ECharts has built-in ARIA and decal patterns; handles large series | Spec schema is ours to maintain |
| Vega-Lite specs | Standard grammar; AI models know it | Spec contains data transforms (bypass of metric allowlist); weaker interactive tables |
| Recharts / Chart.js | Simple React integration | Less built-in accessibility (no decal patterns); fewer chart types |

## Consequences
- The AI can only propose specs that pass the same validation as human edits (REQ-042, REQ-043).
- New chart types are a spec version change plus a renderer change.

## Amendment 2026-12-18 (AIAD-521): widgets on an AI query, and two more chart types
- **Status:** proposed. Tech Lead decisions of 2026-12-18 in the main session: the AI chat builds dashboards, and a widget on a query of the AI is allowed when it shows a clear mark. The Tech Lead's merge of this PR records the decision. The code is in PR #445.
- **Context.** The four approved metrics do not give every figure that a Management user asks for. Before this amendment the AI could answer such a question once with `run_curated_sql`, but it could not put the figure on a dashboard. The spec knew four widget types.
- **Decision.**
  - **The spec still never contains SQL.** A widget on an AI query has the marker `query.ai_query: true` in its spec, alone in `query`. Its SELECT is in the column `app.widget.ai_sql`. A database check keeps the marker and the SQL together.
  - **Only the server writes the SQL.** It comes from the record of the chat thread of the user on the server: the approved change set (ADR-006, Amendment 2026-12-18) or the chart of an answer. No route takes SQL from the browser. A copy of a dashboard copies the SQL. A change of the widget by the user keeps the SQL, and cannot change the widget type.
  - **Execution.** A widget on an AI query does not use `POST /api/query`. The page reads its rows by reference: `GET /api/widgets/{id}/ai-query` for a saved widget, and one route each for a step of a pending proposal and for the chart of an answer. Each run passes the checks of `run_curated_sql` again (one SELECT on `curated`, the function allow-list, the check for sensitive data), and runs as `aiad_ai`, read-only, with a time limit, with the tenant and the roles of the user who looks at the widget. A result has at most 500 rows.
  - **Limits.** A dashboard holds at most 6 widgets on an AI query. The date filter and the client filter of the dashboard do not change such a widget.
  - **The mark.** Each such widget shows "AI query, not an approved metric" and a control that shows the SQL, on the dashboard, on the proposal card, in the preview and under an answer.
  - **Chart types.** `type` also takes `area` and `donut`. A bar with two or more series reads `options.stacked` and `options.horizontal`. These are additions to spec version 1: every spec of before stays valid. A spec version change is necessary only for a change that makes a stored spec invalid or changes its meaning. This replaces the consequence "New chart types are a spec version change plus a renderer change".
  - **Donut rules.** A donut shows parts of one total: at most 6 parts, the smallest ones as "Other". The AI tools refuse a donut on a metric unless the metric gives parts of one total (now only `hours`) and the query has exactly one dimension. The custom widget form offers the four types of before; only the AI chat builds an area chart or a donut.
- **Reasons.** The marker keeps the spec declarative and keeps the rule "the browser never sends SQL". The same SQL checks as for a live answer mean no new trust: the user could already run this SELECT through the chat. The checks at each run cover a view or a rule that changes after the widget is saved. The mark keeps the difference to an approved metric visible (PRD goal G5, trust).
- **Alternatives considered.**
  - The SQL inside the spec: rejected. A widget save from the browser carries the spec, so the browser could set the SQL.
  - A new metric definition for each such figure: rejected for this use. A metric needs an approval and a version; that is too slow for a question in a chat. The approved metric stays the first choice, and the tool descriptions say so.
  - No widget on an AI query: rejected by the Tech Lead (2026-12-18).
- **Consequences.**
  - A second way to get widget data exists beside the metric compiler. Both end in the same read-only role and the same row-level security.
  - A saved query can stop to work when a curated view changes. The widget then shows an error, and the API log has a line with the class of the error.
  - The downgrade of migration 0065 deletes the widgets on an AI query (`docs/runbook.md`).
  - Open: the evaluation set has no case yet for the choice between a metric and an AI query, and for the choice of the chart type.
