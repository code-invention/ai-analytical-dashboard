# AIAD-530: Read the HubSpot pipelines and store the stage name of each deal

**Story:** AIAD-18 · **Requirement IDs:** REQ-006, REQ-016, REQ-009, REQ-018, REQ-077, REQ-088, REQ-090 · **Labels:** backend, data · **Estimate:** M
**Risk:** risk:high — A migration adds two columns to `core.deal`, and the HubSpot sync makes one more read. A stage has no personal data. The follow-up of AIAD-289 changes personal data: the name and the email address of a person that only HubSpot knows follow HubSpot (REQ-018). No auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-289
**Branch:** `feat/AIAD-530-hubspot-stage-names` off `development` · **Approx. changed lines:** 350 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator).

## Goal
A deal shows the name of its stage. `core.deal.stage` holds the HubSpot stage ID. For the default pipeline the ID is a word, but for a custom pipeline it is a number, which a user cannot read. The dashboard widgets of AIAD-531 group the deals by stage and need the name and the order of each stage.

## Context
- The HubSpot connector reads `GET /crm/v3/pipelines/deals` at the start of each run and stores one `pipeline_stage` record for each stage in `raw.record`: the pipeline ID, name and display order, and the stage ID, name and display order.
- Migration 0066 adds `core.deal.stage_label` and `core.deal.stage_position`.
- The run-end hook of HubSpot becomes `map_deferred_hubspot`: it sets the company of each deal (`link_deal_companies`, AIAD-289) and then the stage name and position (`label_deal_stages`).
- The sign-in asks for `crm.objects.deals.read`. The HubSpot documentation that was read on 2026-12-23 did not show the scope list of the pipelines path. So the read is tolerant: a 403 does not stop the run.

## Constraints
- Only allowlisted fields reach `raw.record` (REQ-077). A stage has no personal data.
- The access test (REQ-090) does not read the pipelines, so a missing pipelines permission does not block a connection.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Follow-ups from the review of PR #452 (AIAD-289), in this PR
- A person that only HubSpot knows follows HubSpot: the mapper updates its email, and its name when HubSpot sends one. A person with an identity of another source keeps its name and email (REQ-018).
- `core.person` (new owners only) is in the table lists of `docs/architecture.md` and `docs/technical/connectors.md`.
- `docs/technical/data-model.md` states that a removed deal-company link can stay until the nightly reconcile.

## Out of scope
- Widgets and metrics for the pipeline (AIAD-531).
- The win probability of a stage and a currency per deal.

## Done when
- [x] Given a HubSpot account with a pipeline and its stages, when a sync run ends, then each deal has the name and the position of its stage (REQ-006, REQ-016).
- [x] Given two pipelines, then the stage name starts with the name of its pipeline.
- [x] Given a stage that left `raw.record`, then the next run end clears the stage name of its deals (REQ-009).
- [x] Given HubSpot answers 403 to the pipelines read, then the run goes on and stores no stage. Given another error, then the run fails.
- [x] Given HubSpot answers 403 to the pipelines read, then the nightly reconcile leaves the stored stages alone and the delete guard does not stop (REQ-009).
- [x] Given a stage without a name, then its deals have no stage name. Given a display order outside 0 to 999, then it is not stored.
- [x] Given the access test, then it does not read the pipelines (REQ-090).
- [x] Only the names and the display order of a pipeline and its stages are stored (REQ-077).
- [x] The Data sources page names the new entity "pipeline stage" and "pipeline stages" (REQ-088).
- [x] Given a person that only HubSpot knows, when HubSpot sends a new name or email, then the person has them. Given a person with a MOCO identity, then its name and email do not change (REQ-018).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/connectors/hubspot tests/db tests/compliance`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-530 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
