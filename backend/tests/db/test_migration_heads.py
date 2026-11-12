import pytest
from alembic.script import ScriptDirectory

from .conftest import alembic_config


@pytest.mark.req("REQ-016")
def test_req016_alembic_has_exactly_one_head() -> None:
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()
    assert len(heads) == 1, f"merge the Alembic branches, heads: {heads}"
