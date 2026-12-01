---
name: gate-pack
description: Prepare a one-page gate decision pack for the Tech Lead. Use at the end of every phase.
---
1. Run `/analyze` for the gate's phase (Gate 1 → 1 … Gate 4 → 4; PoC kickoff → 3). It writes `docs/traceability.md`.
2. Copy `templates/gate-pack.md` to `project/decisions/gate-<n>.md`. Fill every section with facts and links, max one page. Status stays `pending`.
3. Put the `/analyze` summary in "Traceability"; every gap also becomes a numbered decision for the Tech Lead.
4. Highlight decisions the Tech Lead must make as a numbered list with a recommendation each. List `risk:high` items. Include token spend so far vs cap.
5. For Gate 2 and the PoC kickoff: if the stack has a frontend and `design.provider` in `project/project.yaml` is missing or `none`, list it as a numbered decision with a recommendation. If it is `claude-design`, record `design.url` and `design.design_system_url` as the design source of truth. Agents read them with the Artifact tool and stop and escalate when it is unavailable.
