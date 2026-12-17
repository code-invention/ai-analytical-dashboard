"""Until AIAD-497 the Admin API and the overview do not offer Asana."""

import pytest

from aiad.admin.connectors import API_SOURCES
from aiad.admin.sync_overview import OFFERED_SOURCES
from aiad.sync.http import SOURCE_HOSTS


@pytest.mark.req("REQ-098")
def test_req098_asana_has_a_host_but_the_admin_api_and_the_overview_do_not_list_it() -> None:
    assert SOURCE_HOSTS["asana"] == ("app.asana.com",)
    assert "asana" not in API_SOURCES
    assert "asana" not in OFFERED_SOURCES
    assert set(API_SOURCES) == {"moco", "jira", "teamos", "hubspot"}
