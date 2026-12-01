import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from aiad import cli
from aiad.config import Settings
from aiad.connectors.moco.areas import AREAS, DEFAULT_ENTITIES, area_states, load_areas
from aiad.tenancy.worker import run_job
from auth.test_roles import _settings
from connectors.moco.test_areas import _seed_config
from db.conftest import migrated_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url


@pytest.fixture
def settings(migrated_url: str, monkeypatch: pytest.MonkeyPatch) -> Settings:  # noqa: F811
    value = _settings(migrated_url)
    monkeypatch.setattr(cli, "get_settings", lambda: value)
    return value


async def _load(url: str, tenant: str) -> frozenset[str]:
    async def job(session: AsyncSession) -> frozenset[str]:
        return await load_areas(session, tenant)

    engine = create_async_engine(role_url(url, "aiad_worker"))
    try:
        return await run_job(engine, tenant, job)
    finally:
        await engine.dispose()


def _config(url: str, tenant: str) -> object:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return conn.scalar(
                text("SELECT config FROM app.connector WHERE tenant_id = :t AND source = 'moco'"),
                {"t": tenant},
            )
    finally:
        engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_show_lists_all_nine_areas_with_the_default_for_a_tenant_without_config(
    migrated_url: str,  # noqa: F811
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed_config(migrated_url, TENANT, None)
    assert await cli._moco_areas(TENANT, None) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(AREAS) == 9
    on = {line.split(":")[0] for line in lines if line.endswith(": on")}
    assert on == {"users", "absences", "time_entries"}


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_set_changes_one_tenant_and_the_next_load_uses_it(
    migrated_url: str,  # noqa: F811
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed_config(migrated_url, TENANT, None)
    _seed_config(migrated_url, OTHER_TENANT, '{"areas": {"invoices": true}, "keep": 1}')
    other_before = _config(migrated_url, OTHER_TENANT)
    assert await cli._moco_areas(TENANT, {"projects": True, "absences": False}) == 0
    assert await _load(migrated_url, TENANT) == (DEFAULT_ENTITIES - {"absence"}) | {
        "project",
        "task",
        "budget",
    }
    states = area_states(_config(migrated_url, TENANT))
    assert states["projects"] is True and states["absences"] is False
    assert len(_config(migrated_url, TENANT)["areas"]) == 9  # type: ignore[index]
    assert _config(migrated_url, OTHER_TENANT) == other_before
    capsys.readouterr()
    assert await cli._moco_areas(TENANT, None) == 0
    assert "projects: on" in capsys.readouterr().out


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_set_keeps_other_config_keys_and_earlier_areas(
    migrated_url: str,  # noqa: F811
    settings: Settings,
) -> None:
    _seed_config(migrated_url, TENANT, '{"areas": {"invoices": true}, "keep": 1}')
    assert await cli._moco_areas(TENANT, {"clients": True}) == 0
    config = _config(migrated_url, TENANT)
    assert config["keep"] == 1  # type: ignore[index]
    assert config["areas"]["invoices"] is True and config["areas"]["clients"] is True  # type: ignore[index]


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_unknown_tenant_exits_1_and_writes_nothing(
    migrated_url: str,  # noqa: F811
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert await cli._moco_areas("no-such-tenant", {"projects": True}) == 1
    assert "unknown tenant" in capsys.readouterr().err
    assert await cli._moco_areas("no-such-tenant", None) == 1
    assert _config(migrated_url, "no-such-tenant") is None


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_a_broken_stored_config_exits_1(
    migrated_url: str,  # noqa: F811
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed_config(migrated_url, TENANT, '{"areas": {"bogus": true}}')
    assert await cli._moco_areas(TENANT, {"projects": True}) == 1
    assert "unknown moco areas" in capsys.readouterr().err
    assert _config(migrated_url, TENANT) == {"areas": {"bogus": True}}


@pytest.mark.req("REQ-086")
@pytest.mark.parametrize(
    "args",
    [
        ["--on", "nope"],
        ["--off", "users,nope"],
        ["--on", "projects", "--off", "projects"],
        [],
    ],
)
def test_req086_set_rejects_bad_input_with_exit_code_2_before_any_connection(
    args: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["moco-areas", "set", TENANT, *args])
    assert exit_info.value.code == 2
    assert capsys.readouterr().err


@pytest.mark.req("REQ-086")
def test_req086_set_passes_the_parsed_areas_to_the_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, bool] | None]] = []

    async def fake(tenant: str, changes: dict[str, bool] | None) -> int:
        calls.append((tenant, changes))
        return 0

    monkeypatch.setattr(cli, "_moco_areas", fake)
    assert (
        cli.main(["moco-areas", "set", TENANT, "--on", "projects, clients", "--off", "users"]) == 0
    )
    assert cli.main(["moco-areas", "show", TENANT]) == 0
    assert calls == [
        (TENANT, {"projects": True, "clients": True, "users": False}),
        (TENANT, None),
    ]
