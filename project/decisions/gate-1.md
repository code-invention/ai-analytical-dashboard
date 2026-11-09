---
gate: 1
status: pending        # pending | approved | rejected
prepared_by: orchestrator
prepared_at: 2026-11-09
decided_by:
decided_at:
---
# Gate 1: Scope

## Summary (3 lines max)
Discovery turned the PRD into 84 requirements (65 stories, 19 NFRs) in 12 epics and 84 backlog stories. The scope matches PRD features 4.1–4.11 and success criteria SC1–SC11.
Basis: `docs/prd.md` up to commit 5c81602 (IT Ops, "switch hosting to SSH deploys", 2026-11-09). That commit landed on `development` after Discovery started; Discovery read §7 from it, and the hosting items below follow it.
Four open questions block this gate (decisions 1–4). Hosting and repo-protection items are Gate 2 decisions and are listed for information only.

## What was produced
- Requirements: `docs/requirements.md` (REQ-001 to REQ-084; Must 77, Should 2, Could 5)
- Open questions: `docs/open-questions.md` (OQ-01 to OQ-42, each with a proposed default and a "when")
- Backlog: epics AIAD-1 to AIAD-12, stories AIAD-13 to AIAD-96 (AIAD-(12+n) = REQ-n), board `docs/backlog.md`
- Traceability: `docs/traceability.md`
- Should: REQ-042, REQ-043 (4.7 AI widgets). Could: REQ-014, REQ-015 (4.2 webhooks), REQ-023 (Jira text index), REQ-044, REQ-045 (4.8 Claude, GitHub)

## Decisions needed from the Tech Lead
Blocking Gate 1:
1. **OQ-01 Real data outside production / EW-Tec agreement.** Recommendation: real Code Invention data in Dev and Staging (your decision of 2026-11-04, ADR at Gate 2); EW-Tec data reaches Dev/Staging only after EW-Tec's written agreement is on file (`docs/ai-usage-policy.md`); until then the EW-Tec tenant uses synthetic data or no data.
2. **OQ-03 EW-Tec UAT owner, metric approver and sign-off person.** The COO cannot see EW-Tec data (tenant isolation). Recommendation: name an EW-Tec contact before Sprint 1.
3. **OQ-04 Which sources EW-Tec connects** (SC2 assumes all four for both companies). Recommendation: confirm per source; missing sources come through uploads (4.9), and SC2 is adjusted for EW-Tec.
4. **OQ-22 Lawful basis for per-person utilization and hours** (employee data, GDPR). Recommendation: name who checks (DPO or DPIA, employee information) and a date before the first real sync.

Accept as defaults now (answer later, at the listed time):
5. All other OQs (OQ-05 to OQ-42 except the above) proceed on their proposed defaults until answered. Recommendation: approve.
6. Proposed measurable targets that the PRD does not state (e.g. p95 for the 2 s dashboard load, ≥10 prompt-injection test cases, Capacity & Delivery dashboard content, OQ-18) are marked "proposed" in `docs/requirements.md`. Recommendation: accept as working targets.

For Gate 2 (no action at Gate 1):
- **Production protection on GitHub Free (OQ-30):** no branch protection, CODEOWNERS enforcement or required reviewers on private repos. Proposed: (A) actor guard in the production deploy workflow so only `orges-ci` can start it; (D) separate production VM before go-live; plus the PRD's server-side controls (forced-command deploy keys, IT Ops owns `compose.yaml`/`.env`). CODEOWNERS for IT Ops is not enforced on Free.
- **Production deploy trigger (OQ-40):** the revised PRD proposes `deploy.yml` deploying on every push to `main`; CLAUDE.md requires a manual, gated `deploy-prod` after Gate 4. Recommendation: manual only (the PRD allows `workflow_dispatch`).
- **Dev and Staging from Sprint 1 (OQ-41):** the revised PRD adds them "when the team needs them"; the Dev-on-merge / Staging-daily flow and `/qa` need them from Sprint 1.
- **SSH open to the internet for the deploy user (OQ-42):** accept with key-only, forced command, banning; review in the endpoint security review.
- **ADR: real data outside production (OQ-01)** — exception to CLAUDE.md "synthetic data outside production".
- **ADR: app secrets in `/opt/stacks/aiad-<env>/.env` on the VM (OQ-02)** — exception to "secrets only in GitHub/Azure". Deploy secrets `AIAD_DEPLOY_KEY`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS` stay in GitHub.
- **IT Ops deliverables:** `deploy/compose.yaml` and `deploy/.env.example` (env var names) come after Gate 2.
- **Staging schedule (OQ-32):** PRD says daily; `promote-staging.yml` cron is Mon–Fri. Small open point.
- **OpenAI EU eligibility (OQ-09):** confirm before Sprint 2; fallback Azure OpenAI EU.

Before Sprint 1 (Gate 3):
- **GitHub bot account for agent PRs (OQ-31):** needed, because you cannot approve PRs opened from your own account.

## Traceability (/analyze)
- Phase checked: 1; requirements: 84; with gaps: 0 (full table: `docs/traceability.md`)
- Gaps: none. At phase 1 only IDs are required; design, tasks and tests follow at Gates 2–4. No references to unknown REQ IDs.

## Standards check
- [x] Industry standards (security, testing, accessibility) captured as NFRs: OWASP-relevant security, RLS tenant isolation, WCAG 2.1 AA, GDPR minimization and EU residency (REQ-066 to REQ-084)
- [x] Code-invention internal standards: conflicts with CLAUDE.md surfaced (real data outside production, secrets on the VM, production deploy trigger)
- [x] High-risk items identified (`risk:high`) and listed under risks

## Risks and open questions
- `risk:high` (34 REQs, labelled on the backlog items): source access and personal-data sync (REQ-002, 003, 005, 006, 009, 014, 018, 046, 057), data model and AI data access (REQ-016, 019, 037, 039, 043), login, roles and audit (REQ-050 to 056), backups, alerts and production deploy (REQ-061, 063, 064), security and data NFRs (REQ-066 to 070, 077, 078, 079, 082, 084).
- GitHub Free: repo rules cannot be enforced; the VM relies on server-side controls (Gate 2).
- Single developer, December go-live (OQ-36): cut order per PRD §4 (webhooks → Claude/GitHub → AI widgets).
- The PRD changed during Discovery (commit 5c81602); further §7 changes may need a requirements update.

## Cost
- Token spend so far: about 0.2 M subagent tokens for Discovery (product-analyst, Opus) plus Orchestrator; $ value not measurable from inside the agent. Please read `/cost` in your session and add it to `docs/metrics.md`. Cap: $500 (pause at 80% = $400).
- Estimated hosting cost: Gate 2 (own VM provided by IT Ops).

## Tech Lead notes
