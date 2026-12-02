"""State of the agent graph: the chat history and the tool calls of the running question."""

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    # Tool calls the model made for the current question; the guard resets it every turn.
    tool_calls: int
