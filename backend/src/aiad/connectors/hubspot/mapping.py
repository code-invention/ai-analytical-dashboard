"""HubSpot payload to raw record fields (REQ-006, REQ-077).

Each mapper builds a new flat dict from named properties only. Contacts, notes, emails and
activity history are never requested and never mapped. Owners keep name and email (architecture
section 9, PII inventory); no other personal detail enters a result. `ALLOWLISTS` repeats the
same names for the single raw write path.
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
ALLOWLISTS: Mapping[str, frozenset[str]] = {
    "company": COMPANY_FIELDS,
    "deal": DEAL_FIELDS,
    "owner": OWNER_FIELDS,
    "deal_company": DEAL_COMPANY_FIELDS,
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


def link(deal_id: str, company_id: str) -> tuple[str, dict[str, Any]]:
    return f"{deal_id}-{company_id}", {"deal_id": deal_id, "company_id": company_id}
