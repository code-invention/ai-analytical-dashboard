"""Agent tool `search_knowledge`: hybrid search over the text sources (REQ-038, REQ-022).

Each hit returns as a data block with its source and ID, so the answer can cite the page. The
tenant and the user come from the session the server opens, never from an argument.
"""

from collections.abc import Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date
from uuid import UUID

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.data_blocks import data_block
from aiad.knowledge.search import KnowledgeFilters, search

OpenSession = Callable[[], AbstractAsyncContextManager[AsyncSession]]
Embed = Callable[[str], Awaitable[Sequence[float]]]

NO_RESULT = "No result."
MAX_HITS = 10
DESCRIPTION = (
    "Search the text sources (Jira, TeamOS and other documents) for client context and"
    " processes. Returns the best passages as data blocks. Cite the source and ID of each"
    " passage you use. Use resolve_entity first to get a client_id."
)


class SearchKnowledgeInput(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    client_id: UUID | None = Field(default=None, description="Client ID from resolve_entity")
    source: str | None = Field(default=None, description="Limit to one source, for example jira")
    date_from: date | None = None
    date_to: date | None = None
    limit: int = Field(default=5, ge=1, le=MAX_HITS)


def build_search_knowledge_tool(open_session: OpenSession, embed: Embed) -> BaseTool:
    async def run(
        query: str,
        client_id: UUID | None = None,
        source: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 5,
    ) -> str:
        vector = await embed(query)
        filters = KnowledgeFilters(
            str(client_id) if client_id else None, source, date_from, date_to
        )
        async with open_session() as session:
            hits = await search(session, query, vector, filters, limit)
        blocks = [
            data_block(
                h.source,
                h.source_id,
                {"text": h.text, "date": h.doc_date, "clientId": h.client_id},
                url=h.source_url,
            )
            for h in hits
        ]
        return "\n".join(blocks) if blocks else NO_RESULT

    return StructuredTool.from_function(
        coroutine=run,
        name="search_knowledge",
        description=DESCRIPTION,
        args_schema=SearchKnowledgeInput,
        handle_tool_error=True,
        handle_validation_error=lambda e: f"Invalid input: {e}",
    )
