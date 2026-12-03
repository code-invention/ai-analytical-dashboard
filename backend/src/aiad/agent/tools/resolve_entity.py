"""Agent tool `resolve_entity`: map a name to an AIAD client or project (REQ-038).

Names are scored by trigram similarity in process: a tenant holds few clients and projects, and
no database extension is needed. A name that fits more than one record returns every candidate
and an instruction to ask the user which one is meant. Rows come from `curated.v_entity_name`
(AIAD registry records only, not source-system copies) inside the caller's tenant transaction,
so RLS decides which records exist.
"""

import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.data_blocks import data_block

OpenSession = Callable[[], AbstractAsyncContextManager[AsyncSession]]

THRESHOLD = 0.3
SUBSTRING_SCORE = 0.8
CLEAR_GAP = 0.15
MAX_CANDIDATES = 5
NO_MATCH = "No client or project matches this name. Ask the user for the exact name."
ASK = (
    "More than one record fits this name. Do not pick one. Ask the user which one they mean,"
    " and list the candidates by name."
)
DESCRIPTION = (
    "Map a client or project name, such as 'Acme', to its AIAD ID. Returns one data block per"
    " match. If the name is ambiguous, ask the user which record they mean."
)
_WORD = re.compile(r"\w+")
_ROWS = text("SELECT kind, id, name, client_id FROM curated.v_entity_name")


class ResolveEntityInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@dataclass(frozen=True)
class Candidate:
    kind: str
    id: str
    name: str
    score: float


def _trigrams(value: str) -> set[str]:
    grams: set[str] = set()
    for word in _WORD.findall(value.lower()):
        padded = f"  {word} "
        grams.update(padded[i : i + 3] for i in range(len(padded) - 2))
    return grams


def similarity(query: str, name: str) -> float:
    q, n = query.strip().lower(), name.strip().lower()
    if q == n:
        return 1.0
    a, b = _trigrams(q), _trigrams(n)
    trigram = len(a & b) / len(a | b) if a | b else 0.0
    contained = q in n or n in q
    return max(trigram, SUBSTRING_SCORE) if contained and q else trigram


def pick(query: str, records: list[tuple[str, str, str]]) -> tuple[list[Candidate], bool]:
    """Return the best candidates and whether the name is ambiguous."""
    scored = sorted(
        (
            c
            for c in (Candidate(k, i, n, similarity(query, n)) for k, i, n in records)
            if c.score >= THRESHOLD
        ),
        key=lambda c: (-c.score, c.name, c.id),
    )[:MAX_CANDIDATES]
    clear = len(scored) == 1 or (len(scored) > 1 and scored[0].score - scored[1].score >= CLEAR_GAP)
    return (scored[:1] if clear else scored), len(scored) > 1 and not clear


def _body(c: Candidate, owners: dict[str, str]) -> dict[str, object]:
    body: dict[str, object] = {"name": c.name, "score": round(c.score, 2)}
    if c.id in owners:  # tells apart projects of the same name under different clients
        body["clientId"] = owners[c.id]
    return body


def build_resolve_entity_tool(open_session: OpenSession) -> BaseTool:
    async def run(name: str) -> str:
        async with open_session() as session:
            # Tools read as aiad_ai (REQ-067), as search() does.
            async with session.begin_nested():
                await session.execute(text("SET LOCAL ROLE aiad_ai"))
                rows = list(await session.execute(_ROWS))
                await session.execute(text("RESET ROLE"))
        records = [(r.kind, str(r.id), r.name) for r in rows]
        owners = {str(r.id): str(r.client_id) for r in rows if r.client_id}
        candidates, ambiguous = pick(name, records)
        if not candidates:
            return NO_MATCH
        blocks = [data_block(c.kind, c.id, _body(c, owners)) for c in candidates]
        return "\n".join([*blocks, ASK] if ambiguous else blocks)

    return StructuredTool.from_function(
        coroutine=run,
        name="resolve_entity",
        description=DESCRIPTION,
        args_schema=ResolveEntityInput,
        handle_tool_error=True,
        handle_validation_error=lambda e: f"Invalid input: {e}",
    )
