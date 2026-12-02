"""Compare the personal columns of the schema with the PII inventory (REQ-077).

`pii_columns.yaml` lists every column that may hold personal data. A column whose name points
to personal data must be in that file, and every listed column must be in architecture
section 9. A new, unlisted column therefore fails here until a reviewer decides on it.
"""

from pathlib import Path

import pytest
from sqlalchemy import Connection, text

HERE = Path(__file__).parent
ARCHITECTURE = HERE.parents[2] / "docs" / "architecture.md"
SCHEMAS = ["agent", "app", "core", "curated", "raw"]
# A column is a candidate when one word of its name is in this set ...
PERSONAL_WORDS = frozenset(
    "address answer approver birthday blob body checkpoint ciphertext comment content cost data"
    " display email embedding error iban metadata name payload phone question reason role roles"
    " salary summary text title tsv created description credit worklog worklogs absence birth dob"
    " street zip postal city mobile mail contact note notes".split()
)
# ... unless its last word marks an ID, a hash or a timestamp.
NON_PERSONAL_SUFFIX = frozenset({"id", "ns", "hash", "at"})


def load_inventory() -> tuple[dict[str, str], set[str]]:
    """Parse the two sections of pii_columns.yaml (a fixed, flat subset of YAML)."""
    personal: dict[str, str] = {}
    reviewed: set[str] = set()
    section = ""
    for line in (HERE / "pii_columns.yaml").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            section = line.rstrip(":")
        elif section == "personal":
            column, _, token = line.strip().partition(": ")
            personal[column] = token.strip('"')
        elif section == "reviewed_not_personal":
            reviewed.add(line.strip().removeprefix("- "))
    return personal, reviewed


def schema_columns(conn: Connection) -> set[str]:
    rows = conn.execute(
        text(
            "SELECT table_schema || '.' || table_name || '.' || column_name"
            " FROM information_schema.columns WHERE table_schema = ANY(:s)"
        ),
        {"s": SCHEMAS},
    )
    return set(rows.scalars())


def looks_personal(column: str) -> bool:
    words = column.split(".")[-1].split("_")
    return words[-1] not in NON_PERSONAL_SUFFIX and any(w in PERSONAL_WORDS for w in words)


def undecided_columns(conn: Connection) -> list[str]:
    personal, reviewed = load_inventory()
    candidates = sorted(c for c in schema_columns(conn) if looks_personal(c))
    return [c for c in candidates if c not in personal and c not in reviewed]


def section_nine() -> str:
    body = ARCHITECTURE.read_text(encoding="utf-8")
    start = body.index("## 9. PII inventory")
    return body[start : body.index("\n## ", start + 1)]


@pytest.mark.req("REQ-077")
def test_req077_every_candidate_column_is_decided_in_the_yaml_list(
    conn: Connection,
) -> None:
    undecided = undecided_columns(conn)
    assert undecided == [], f"decide in pii_columns.yaml and architecture 9: {undecided}"


@pytest.mark.req("REQ-077")
def test_req077_yaml_lists_no_column_that_the_schema_lacks(conn: Connection) -> None:
    personal, reviewed = load_inventory()
    assert sorted((set(personal) | reviewed) - schema_columns(conn)) == []
    assert not set(personal) & reviewed


@pytest.mark.req("REQ-077")
def test_req077_every_personal_column_is_covered_by_the_architecture_inventory() -> None:
    personal, _ = load_inventory()
    inventory = section_nine()
    missing = sorted(c for c, token in personal.items() if token not in inventory)
    assert missing == []


NEVER_STORE_NAMES = (
    "iban credit_number home_address birthday birth_date dob salary worklog absence_type street"
    " zip_code postal_code city mobile mail contact note notes phone"
).split()


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("name", NEVER_STORE_NAMES)
def test_req077_a_new_personal_column_fails_the_inventory_check(
    conn: Connection, name: str
) -> None:
    """DDL runs in the fixture's transaction, which is rolled back."""
    conn.execute(text(f"ALTER TABLE core.person ADD COLUMN {name} text"))  # noqa: S608
    assert undecided_columns(conn) == [f"core.person.{name}"]
