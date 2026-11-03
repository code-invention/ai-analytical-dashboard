---
name: gate-pack
description: Prepare a one-page gate decision pack for the Tech Lead. Use at the end of every phase.
---
1. Run `/analyze` for the gate's phase (Gate 1 → 1 … Gate 4 → 4; PoC kickoff → 3). It writes `docs/traceability.md`.
2. Copy `templates/gate-pack.md` to `project/decisions/gate-<n>.md`. Fill every section with facts and links, max one page. Status stays `pending`.
3. Put the `/analyze` summary in "Traceability"; every gap also becomes a numbered decision for the Tech Lead.
4. Highlight decisions the Tech Lead must make as a numbered list with a recommendation each. List `risk:high` items. Include token spend so far vs cap.
