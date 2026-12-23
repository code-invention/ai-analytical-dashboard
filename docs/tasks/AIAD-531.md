# AIAD-531: Show open deals, open deal value and deals per stage and owner as dashboard widgets

**Story:** AIAD-18 · **Requirement IDs:** REQ-018, REQ-019, REQ-020, REQ-024, REQ-028, REQ-033, REQ-077 · **Labels:** backend, frontend, data · **Estimate:** M
**Risk:** risk:high — Personal data. A migration adds one curated view that shows the name of the deal owner to Management and to the chat model, under the same row-level security as the other curated views. The follow-up of AIAD-530 changes which `core.person` rows the HubSpot sync updates. No auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-289, AIAD-530
**Branch:** `feat/AIAD-531-hubspot-pipeline-widgets` off `development` · **Approx. changed lines:** 450 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator).

## Goal
Management sees the HubSpot pipeline in dashboard widgets. Before this task, the only HubSpot figure is the number of all deals. A user who syncs HubSpot expects the open deals, their value, the deals for each stage and the deals for each owner.

## Context
- Migration 0067 adds the view `curated.v_deal`: one row per deal, with its status, amount and close date, and the names of its stage, owner and company. AIAD-289 stores the status and the owner. AIAD-530 stores the stage name and the stage position.
- The metric compiler has four deal metrics on this view: `pipeline` (all deals, as before), `open_deals`, `open_deal_value` and `deals_by_status`. Each one takes no dimension, or the dimension `stage` or `person` (the deal owner).
- The key of a stage row is a UUID made from the pipeline ID and the stage ID, because a HubSpot stage ID is text and is unique in its pipeline only. The drill-down API takes a UUID.
- The rows per stage come in the order of the pipeline. `POST /api/query` re-orders every result by its columns, so the compiler marks such a result as ranked and the table page keeps its order when the request has no sort.
- The drill-down of a deal metric reads the same view, so the records sum to the figure.
- The add-widget dialog lists six ready HubSpot widgets. The custom widget form offers **Stage** and **Person** for a deal metric.

## Constraints
- A snapshot metric shows the state of now: it takes no time range and no global filter (as `delivery_health`).
- The view shows names and no email address. Each name column is in `backend/tests/compliance/pii_columns.yaml` and in the PII inventory (`docs/architecture.md` §9, REQ-077).
- Amounts in different currencies are added as they are. The HubSpot sync does not store the currency of a deal, so the drill-down shows no currency.
- Two stages with the same position sort by name. This happens when a pipeline has no display order in HubSpot (AIAD-530).
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups from the review of PR #453 (AIAD-530), in this PR
- A person that two HubSpot owners share keeps its name and email. Before, each run gave the person the name of the owner that the mapper read last (REQ-018).
- `docs/architecture.md` §5 and `docs/technical/connectors.md` say which `core.person` rows the HubSpot mapper changes.

## Out of scope
- A HubSpot dashboard that the application creates after the first import (AIAD-535).
- The stage name on the Client 360 page (AIAD-536).
- The views `curated.v_pipeline` and `curated.v_drill_deal` stay. No application code reads them after this task.

## Done when
- [x] Given open, won and lost deals, then `open_deals` counts the open deals only, and `open_deal_value` sums their amounts (REQ-019, REQ-024).
- [x] Given deals in more than one stage, then the result per stage has one row for each stage, in the order of the pipeline. A request with a sort uses that sort.
- [x] Given a deal owner, then the result per person shows the name of the owner. Deals without an owner are in the row "No person".
- [x] Given a selected stage or owner, then the drill-down returns the deals of that value, with names and the client ID for the Client 360 link (REQ-028).
- [x] Given a user without the Management role, or another tenant, then the view gives no row (REQ-019).
- [x] The Metrics page describes each new figure (REQ-020).
- [x] The add-widget dialog lists the six HubSpot widgets, and one click saves the metric and its grouping (REQ-033).
- [x] Given a person with two HubSpot owners, when HubSpot sends a new name for one of them, then the name of the person does not change (REQ-018).
- [x] The chat tool `get_metric` returns the deal metrics without the hidden key and position columns.
- [x] End-to-end check: `cd backend && uv run pytest -q tests/metrics tests/agent/tools tests/dashboards tests/api tests/compliance` and `cd frontend && npx vitest run`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-531 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
