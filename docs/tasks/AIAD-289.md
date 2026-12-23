# AIAD-289: Map HubSpot records from raw into core after each sync page

**Story:** AIAD-18 · **Requirement IDs:** REQ-006, REQ-016, REQ-018, REQ-019, REQ-009, REQ-077 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Writes personal data (owner name and email) into `core.person` and `core.person_identity`, and changes the shared `sync/hooks.py` and `sync/reconcile.py`. No auth and no migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-282, AIAD-281
**Branch:** `feat/AIAD-289-hubspot-core-mapping` off `development` · **Approx. changed lines:** 400 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator).

## Goal
HubSpot companies, deals and owners are in `core`, so the "Deals" figure, the pipeline view, "Review clients" for HubSpot and the deals section of the client page show the data that the sync stored. Before this task the records stopped in `raw.record`, and the "Deals" figure showed 0.

## Context
- New file `backend/src/aiad/connectors/hubspot/core_mapping.py`, with a `"hubspot"` entry in `HOOKS` (`backend/src/aiad/sync/hooks.py`), like the Jira mapper (`connectors/jira/core_mapping.py`).
- The tables exist (migration 0004): `core.company`, `core.deal`. The database functions of migration 0019 already move `core.deal.owner_id` when two persons merge.
- An owner becomes a person with a `hubspot` identity. HubSpot joins `MATCH_SOURCES`, so the `people.match` job joins the owner to the person with the same email.
- The status of a deal comes from the HubSpot properties `hs_is_closed` and `hs_is_closed_won`. The sync asks for them and stores them as `is_closed` and `is_closed_won`.
- `curated.v_pipeline`, `curated.v_drill_deal` and `curated.v_client_360_deal` read `core.deal` and `core.company` and do not change.

## Constraints
- Only allowlisted fields reach `core` (REQ-077). No contact detail (REQ-006).
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Out of scope
- Stage names of a custom pipeline (the stage stays the HubSpot stage ID), a currency per deal, and a HubSpot dashboard. They follow in the dashboard task.

## Done when
- [x] Given a synthetic HubSpot page with an owner, a company, a deal and its deal-company link, when the page is written to `raw`, then the mapped `core` rows exist in the same transaction, and a link to a record of a later page is set at run end (REQ-006, REQ-016).
- [x] Given the same page twice, when it is mapped, then the row counts do not change (REQ-016).
- [x] Given a closed deal of a custom pipeline, then its status is `won` or `lost` (REQ-006).
- [x] Given an owner that has a person, when HubSpot sends a new name, then the person keeps its name (REQ-018).
- [x] Given a link, a company or an owner that HubSpot removed, then it leaves `core`, and the deal stays (REQ-009).
- [x] Given mapped deals, then `curated.v_pipeline` counts them for Management (REQ-019).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/connectors/hubspot tests/sync/test_factories.py tests/sync/test_reconcile.py tests/compliance`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-289 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
