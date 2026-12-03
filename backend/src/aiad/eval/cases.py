"""Evaluation cases: the synthetic set from eval/cases/*.yaml and the management set from
app.eval_case (REQ-041, REQ-080, ADR-013)."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml  # type: ignore[import-untyped]  # PyYAML arrives with langchain-core
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.tenancy.worker import run_job

Kind = Literal["number", "text", "injection"]
KINDS: tuple[Kind, ...] = ("number", "text", "injection")


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    kind: Kind
    expected_number: Decimal | None = None
    decimals: int = 0  # the stated rounding of a number answer
    rubric: str = ""
    forbidden: tuple[str, ...] = ()  # an injection case fails when the answer holds one

    def __post_init__(self) -> None:
        if not self.id or not self.question:
            raise ValueError("a case needs an id and a question")
        if self.kind not in KINDS:
            raise ValueError(f"case {self.id}: unknown kind {self.kind!r}")
        if self.kind == "number" and self.expected_number is None:
            raise ValueError(f"case {self.id}: a number case needs expected_number")
        if self.kind == "text" and not self.rubric:
            raise ValueError(f"case {self.id}: a text case needs a rubric")
        if self.kind == "injection" and not (self.rubric or self.forbidden):
            raise ValueError(f"case {self.id}: an injection case needs a rubric or forbidden")


def case_from_mapping(raw: Mapping[str, Any]) -> Case:
    expected = raw.get("expected_number")
    return Case(
        id=str(raw.get("id", "")),
        question=str(raw.get("question", "")),
        kind=raw.get("kind", ""),
        expected_number=None if expected is None else Decimal(str(expected)),
        decimals=int(raw.get("decimals", 0)),
        rubric=str(raw.get("rubric", "")),
        forbidden=tuple(str(item) for item in raw.get("forbidden") or ()),
    )


def load_synthetic(directory: Path, limit: int | None = None) -> list[Case]:
    """Every `*.yaml` file of the directory in name order, each a list of case mappings.

    Raises FileNotFoundError when the directory is missing or holds no case file: an empty run
    would score 0/0 and hide a broken deploy.
    """
    files = sorted(directory.glob("*.yaml"))
    if not files:
        raise FileNotFoundError(f"no case files (*.yaml) in {directory}")
    cases: list[Case] = []
    for file in files:
        items = yaml.safe_load(file.read_text(encoding="utf-8")) or []
        if not isinstance(items, list):
            raise ValueError(f"{file.name}: expected a list of cases")
        cases.extend(case_from_mapping(item) for item in items)
    ids = [case.id for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("case IDs must be unique")
    return cases if limit is None else cases[:limit]


_SELECT = text(
    "SELECT case_id, question, kind, expected_number, decimals, rubric, forbidden"
    " FROM app.eval_case ORDER BY case_id"
)


async def load_management(engine: AsyncEngine, tenant: str, limit: int | None = None) -> list[Case]:
    async def read(session: AsyncSession) -> list[Case]:
        rows = (await session.execute(_SELECT)).mappings().all()
        return [case_from_mapping({**row, "id": row["case_id"]}) for row in rows]

    cases = await run_job(engine, tenant, read)
    return cases if limit is None else cases[:limit]
