"""HubSpot payload to raw record fields (REQ-006, REQ-077).

Each mapper builds a new flat dict from named properties only. Contacts, notes, emails and
activity history are never requested and never mapped. A deal pipeline gives one record per
stage, with the names and the display order only (AIAD-530). Owners keep name and email
(architecture section 9, PII inventory); no other personal detail enters a result. `ALLOWLISTS`
repeats the same names for the single raw write path.
"""

from collections.abc import Iterator, Mapping
from typing import Any

COMPANY_PROPERTIES = ("name", "domain", "industry")
# `hs_is_closed` and `hs_is_closed_won` are calculated by HubSpot for every pipeline, so the status
# of a deal does not depend on the stage names of a custom pipeline.
DEAL_PROPERTIES = (
    "dealname",
    "pipeline",
    "dealstage",
    "amount",
    "closedate",
    "hubspot_owner_id",
    "hs_is_closed",
    "hs_is_closed_won",
)

COMPANY_FIELDS = frozenset({"name", "domain", "industry", "updated"})
DEAL_FIELDS = frozenset(
    {
        "name",
        "pipeline",
        "stage",
        "amount",
        "close_date",
        "owner_id",
        "is_closed",
        "is_closed_won",
        "updated",
    }
)
OWNER_FIELDS = frozenset({"name", "email", "archived"})
DEAL_COMPANY_FIELDS = frozenset({"deal_id", "company_id"})
# `core.deal.stage_position` is the pipeline order times 1000 plus the stage order.
MAX_POSITION = 999
PIPELINE_STAGE_FIELDS = frozenset(
    {"pipeline_id", "pipeline_label", "pipeline_position", "stage_id", "label", "position"}
)
ALLOWLISTS: Mapping[str, frozenset[str]] = {
    "company": COMPANY_FIELDS,
    "deal": DEAL_FIELDS,
    "owner": OWNER_FIELDS,
    "deal_company": DEAL_COMPANY_FIELDS,
    "pipeline_stage": PIPELINE_STAGE_FIELDS,
}


def _props(raw: Mapping[str, Any]) -> Mapping[str, Any]:
    props = raw.get("properties")
    return props if isinstance(props, Mapping) else {}


def map_company(raw: Mapping[str, Any]) -> dict[str, Any]:
    props = _props(raw)
    return {
        "name": props.get("name"),
        "domain": props.get("domain"),
        "industry": props.get("industry"),
        "updated": raw.get("updatedAt"),
    }


def map_deal(raw: Mapping[str, Any]) -> dict[str, Any]:
    props = _props(raw)
    return {
        "name": props.get("dealname"),
        "pipeline": props.get("pipeline"),
        "stage": props.get("dealstage"),
        "amount": props.get("amount"),
        "close_date": props.get("closedate"),
        "owner_id": props.get("hubspot_owner_id"),
        "is_closed": props.get("hs_is_closed"),
        "is_closed_won": props.get("hs_is_closed_won"),
        "updated": raw.get("updatedAt"),
    }


def map_owner(raw: Mapping[str, Any]) -> dict[str, Any]:
    name = " ".join(str(raw[k]) for k in ("firstName", "lastName") if raw.get(k))
    return {"name": name or None, "email": raw.get("email"), "archived": bool(raw.get("archived"))}


def company_ids(associations: Any) -> Iterator[str]:
    """Company IDs from a v3 `associations` block or a v4 association result list."""
    if isinstance(associations, Mapping):
        associations = (associations.get("companies") or {}).get("results")
    for item in associations if isinstance(associations, list) else []:
        if isinstance(item, Mapping):
            found = item.get("id", item.get("toObjectId"))
            if found is not None:
                yield str(found)


def _label(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _position(value: Any) -> int | None:
    """A display order from 0 to `MAX_POSITION`; another value gives no position, so the
    position of a stage in `core` cannot overflow or run into the next pipeline."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MAX_POSITION else None


def pipeline_stages(raw: Mapping[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """(source ID, fields) for each stage of one deal pipeline; archived ones are left out."""
    pipeline_id, stages = raw.get("id"), raw.get("stages")
    if not isinstance(pipeline_id, str) or not pipeline_id or raw.get("archived"):
        return
    for stage in stages if isinstance(stages, list) else []:
        if not isinstance(stage, Mapping) or stage.get("archived"):
            continue
        stage_id = stage.get("id")
        if not isinstance(stage_id, str) or not stage_id:
            continue
        yield (
            f"{pipeline_id}:{stage_id}",
            {
                "pipeline_id": pipeline_id,
                "pipeline_label": _label(raw.get("label")),
                "pipeline_position": _position(raw.get("displayOrder")),
                "stage_id": stage_id,
                "label": _label(stage.get("label")),
                "position": _position(stage.get("displayOrder")),
            },
        )


def link(deal_id: str, company_id: str) -> tuple[str, dict[str, Any]]:
    return f"{deal_id}-{company_id}", {"deal_id": deal_id, "company_id": company_id}
