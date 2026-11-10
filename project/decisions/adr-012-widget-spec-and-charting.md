---
status: proposed   # proposed | accepted | superseded
date: 2026-11-10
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
