# AIAD-260: Docs: REQ-052 group names and a draft ADR-004 amendment (AIAD-<Tenant>-<Role>)

**Story:** AIAD-62 · **Requirement IDs:** REQ-052 (wording only) · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low (documentation only). No agent runs `git push`; the Tech Lead pushes.
**Depends on:** AIAD-258
**Branch:** `docs/AIAD-260-group-names-req-adr` off `development`
**ADRs:** ADR-004

## Goal
REQ-052 and ADR-004 use the group naming convention `AIAD-<Tenant>-<Role>` that IT Operations introduced on 2026-11-24 (AIAD-257).

## Changes
1. `docs/requirements.md`, REQ-052: change the story and the two group acceptance criteria to `AIAD-<Tenant>-Management` and `AIAD-<Tenant>-Admin`.
2. ADR-004: add an "Amendments" section with one line, marked **DRAFT, needs the Tech Lead's signature**. The ADR text above it stays unchanged.

## Done when
- `node scripts/backlog.mjs check` passes. No group object IDs or account names. Local commits only.
