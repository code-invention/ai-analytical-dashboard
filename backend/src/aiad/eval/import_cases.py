"""Import of the management evaluation cases into app.eval_case (AIAD-213, REQ-080, REQ-078).

The file holds real management questions. The import never prints or logs case text: an error
names the case by its position and ID, and the problem, never the value. One import replaces
all earlier cases of the tenant, because `load_management` runs every row of the tenant: an
append would keep cases that Management has since removed from the file.
"""

import re
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, cast

import yaml  # type: ignore[import-untyped]
from sqlalchemy import CursorResult, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.eval.cases import KINDS, Case
from aiad.tenancy.context import TenantContext, tenant_session

_FIELDS = {"id", "question", "kind", "expected_number", "decimals", "rubric", "forbidden"}
_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_MAX_DECIMALS = 6  # the CHECK of app.eval_case.decimals

_DELETE = text("DELETE FROM app.eval_case WHERE tenant_id = :tenant")
_INSERT = text(
    "INSERT INTO app.eval_case (tenant_id, case_id, kind, question, expected_number, decimals,"
    " rubric, forbidden) VALUES (:tenant, :id, :kind, :question, :expected_number, :decimals,"
    " :rubric, :forbidden)"
)


class CaseFileError(ValueError):
    """The file is not valid. The message lists problems and holds no case text."""


def _case(position: int, raw: object) -> tuple[Case | None, list[str]]:
    if not isinstance(raw, Mapping):
        return None, [f"case {position}: must be a mapping"]
    label = f"case {position}"
    case_id = raw.get("id")
    if isinstance(case_id, str) and _ID.fullmatch(case_id):
        label += f" ({case_id})"
    # A key comes from the confidential file and may be question text: echo it only as an ID.
    unknown = sorted(set(raw) - _FIELDS, key=str)
    errors = [
        f"{label}: unknown field {name!r}"
        for name in unknown
        if isinstance(name, str) and _ID.fullmatch(name)
    ]
    hidden = sum(1 for name in unknown if not (isinstance(name, str) and _ID.fullmatch(name)))
    if hidden:
        errors.append(f"{label}: unknown field ({hidden} not shown)")
    errors += [
        f"{label}: {name} must be a non-empty string"
        for name in ("id", "question")
        if not isinstance(raw.get(name), str) or not raw[name].strip()
    ]
    if isinstance(case_id, str) and not _ID.fullmatch(case_id):
        errors.append(f"{label}: id must match [A-Za-z0-9._-]{{1,64}}")
    if raw.get("kind") not in KINDS:
        errors.append(f"{label}: kind must be one of {', '.join(KINDS)}")
    number = raw.get("expected_number")
    if number is not None and (isinstance(number, bool) or not isinstance(number, int | float)):
        errors.append(f"{label}: expected_number must be a number")
    decimals = raw.get("decimals", 0)
    if isinstance(decimals, bool) or not isinstance(decimals, int):
        errors.append(f"{label}: decimals must be an integer")
    elif not 0 <= decimals <= _MAX_DECIMALS:
        errors.append(f"{label}: decimals must be 0 to {_MAX_DECIMALS}")
    if not isinstance(raw.get("rubric", ""), str):
        errors.append(f"{label}: rubric must be a string")
    forbidden = raw.get("forbidden") or []
    if not isinstance(forbidden, list) or not all(isinstance(x, str) and x for x in forbidden):
        errors.append(f"{label}: forbidden must be a list of non-empty strings")
    if errors:
        return None, errors
    try:
        return _build(raw), []
    except ValueError as error:  # the Case rules; the message names the ID, not the text
        return None, [f"{label}: {str(error).partition(': ')[2]}"]


def _build(raw: Mapping[str, Any]) -> Case:
    number = raw.get("expected_number")
    return Case(
        id=raw["id"],
        question=raw["question"],
        kind=raw["kind"],
        expected_number=None if number is None else Decimal(str(number)),
        decimals=raw.get("decimals", 0),
        rubric=raw.get("rubric", ""),
        forbidden=tuple(raw.get("forbidden") or ()),
    )


def parse_cases(content: str) -> list[Case]:
    """Parse and validate the whole file. Raises CaseFileError with every problem found."""
    try:
        items = yaml.safe_load(content)
    except yaml.YAMLError as error:  # str(error) quotes the file: report the position only
        mark = getattr(error, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark is not None else ""
        raise CaseFileError(f"the file is not valid YAML{where}") from None
    if not isinstance(items, list) or not items:
        raise CaseFileError("the file must hold a non-empty list of cases")
    cases: list[Case] = []
    errors: list[str] = []
    for position, raw in enumerate(items, start=1):
        case, problems = _case(position, raw)
        errors += problems
        if case is not None:
            cases.append(case)
    ids = [case.id for case in cases]
    errors += [f"duplicate id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    if errors:
        raise CaseFileError("\n".join(errors))
    return cases


async def replace_cases(engine: AsyncEngine, tenant: str, cases: list[Case]) -> int:
    """Replace the management cases of the tenant in one transaction; return the old count.

    Needs the owner role: only aiad_owner writes app.eval_case. The owner has BYPASSRLS, so the
    explicit tenant_id and the foreign key to app.tenant scope the rows (as for excluded pages).
    """
    context = TenantContext(tenant, "cli", ("admin",))
    async with tenant_session(engine, context) as session:
        removed = cast(CursorResult[Any], await session.execute(_DELETE, {"tenant": tenant}))
        count = removed.rowcount
        await session.execute(
            _INSERT,
            [
                {
                    "tenant": tenant,
                    "id": c.id,
                    "kind": c.kind,
                    "question": c.question,
                    "expected_number": c.expected_number,
                    "decimals": c.decimals,
                    "rubric": c.rubric,
                    "forbidden": list(c.forbidden),
                }
                for c in cases
            ],
        )
    return count
