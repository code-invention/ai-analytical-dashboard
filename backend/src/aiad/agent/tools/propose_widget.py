"""The propose_widget tool: validate a widget spec, then pause the graph for approval (REQ-042).

The tool never writes to `app`. `interrupt()` saves the pending proposal in the checkpoint, so it
survives an API restart (REQ-040). The server fixes the user and the dashboard; the model passes
only the spec and, for a change, the widget ID. On resume the graph gets the user's decision;
the API applies an approved proposal (REQ-043), not this tool.
"""

import hashlib
import json
from collections.abc import Awaitable, Callable
from typing import Annotated, Any
from uuid import NAMESPACE_URL, uuid5

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, ToolException, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import interrupt
from pydantic import ValidationError

from aiad.dashboards.spec import WidgetSpec

# Reads the current spec of a widget the user may see on this dashboard; None when there is none.
CurrentSpecLoader = Callable[[str], Awaitable[dict[str, Any] | None]]

ONE_PER_TURN = (
    "Only one widget proposal per turn is allowed. "
    "The user can ask for the next widget in a new message."
)


def _turn_has_proposal(messages: list[AnyMessage], call_id: str) -> bool:
    """True when an earlier propose_widget call of this turn counts as its proposal.

    A call counts when it has no result yet (paused) or its result is not an error. A call the
    tool rejected (invalid spec) does not count, so the model can correct it (ADR-006, 2026-12-07).
    Read from the thread, not a counter: the tool re-runs on resume, also in another process.
    """
    start = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    failed = {
        m.tool_call_id
        for m in messages[start + 1 :]
        if isinstance(m, ToolMessage) and m.status == "error"
    }
    for message in messages[start + 1 :]:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["id"] == call_id:
                    return False
                if call["name"] == "propose_widget" and call["id"] not in failed:
                    return True
    return False


def spec_hash(spec: WidgetSpec) -> str:
    """SHA-256 of the canonical spec; the approval record must carry the same hash (REQ-043)."""
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def make_propose_widget(
    *, user_id: str, dashboard_id: str, load_current: CurrentSpecLoader
) -> BaseTool:
    @tool
    async def propose_widget(
        spec: dict[str, Any],
        tool_call_id: Annotated[str, InjectedToolCallId],
        state: Annotated[dict[str, Any], InjectedState],
        target_widget_id: str | None = None,
    ) -> str:
        """Propose a new widget, or a change to an existing one, for the user to approve.

        Pass the full widget spec. Set target_widget_id to change that widget. Nothing is
        saved until the user approves; the result tells whether the user approved or rejected.
        """
        if _turn_has_proposal(state["messages"], tool_call_id):
            raise ToolException(ONE_PER_TURN)
        try:
            valid = WidgetSpec.model_validate(spec)
        except ValidationError as error:
            # Plain messages (no input echo) let the model correct the spec.
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()
            )
            raise ToolException(f"Invalid widget spec: {problems}") from error

        current: dict[str, Any] | None = None
        if target_widget_id is not None:
            current = await load_current(target_widget_id)
            if current is None:
                raise ToolException("Unknown widget: the user cannot change it.")

        digest = spec_hash(valid)
        # The tool re-runs from the top on resume, so the ID derives from stable inputs.
        proposal_id = str(uuid5(NAMESPACE_URL, f"{tool_call_id}:{digest}"))
        proposal = {
            "id": proposal_id,
            "spec": valid.model_dump(mode="json"),
            "spec_hash": digest,
            "user_id": user_id,
            "dashboard_id": dashboard_id,
            "target_widget_id": target_widget_id,
            "current_spec": current,
        }
        decision = interrupt({"proposal": proposal})
        approved = isinstance(decision, dict) and decision.get("approved") is True
        return json.dumps(
            {"proposal_id": proposal_id, "status": "approved" if approved else "rejected"}
        )

    # ToolException text goes back to the model as the tool result, so it can fix the spec.
    propose_widget.handle_tool_error = True
    return propose_widget
