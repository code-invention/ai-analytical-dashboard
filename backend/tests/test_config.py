import base64

import pytest
from pydantic import SecretStr, ValidationError

from aiad.config import Settings
from aiad.main import create_app

SECRET_FIELDS = [name for name, f in Settings.model_fields.items() if f.annotation is SecretStr]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # BaseSettings reads the process env; an exported secret must not leak into these tests.
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


@pytest.mark.req("REQ-070")
def test_req_070_secret_fields_are_discovered() -> None:
    assert "session_secret" in SECRET_FIELDS
    assert len(SECRET_FIELDS) >= 8


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize("env", ["dev", "staging", "production"])
@pytest.mark.parametrize("field", SECRET_FIELDS)
def test_req_068_placeholder_secret_is_rejected_and_not_echoed(field: str, env: str) -> None:
    with pytest.raises(ValueError, match=field.upper()) as exc:
        Settings(aiad_env=env, **{field: "# secret"})  # type: ignore[arg-type]
    assert "# secret" not in str(exc.value)


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize("value", ["  # secret", "#"])
def test_req_070_placeholder_variants_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError, match="SESSION_SECRET") as exc:
        Settings(aiad_env="dev", session_secret=SecretStr(value))
    assert value not in str(exc.value).replace("'#'", "")


@pytest.mark.req("REQ-070")
def test_req_070_value_with_trailing_note_is_not_a_placeholder() -> None:
    settings = Settings(aiad_env="dev", session_secret=SecretStr("x # note"))
    assert settings.session_secret.get_secret_value() == "x # note"


@pytest.mark.req("REQ-070")
def test_req_070_empty_secrets_are_allowed_in_dev() -> None:
    assert Settings(aiad_env="dev").session_secret.get_secret_value() == ""


def _stage_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    for name in ("AIAD_APP_DB_PASSWORD", "SESSION_SECRET", "CREDENTIALS_ENCRYPTION_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AIAD_ENV", "staging")
    for name, value in values.items():
        monkeypatch.setenv(name, value)


@pytest.mark.req("REQ-070")
def test_req070_owner_commands_load_settings_without_app_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stage_env(monkeypatch, AIAD_OWNER_DB_PASSWORD="owner-pw")  # noqa: S106
    assert Settings().owner_database_url().password == "owner-pw"  # noqa: S105


@pytest.mark.req("REQ-066")
def test_req066_worker_loads_settings_without_app_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = base64.b64encode(bytes(range(32))).decode()
    _stage_env(monkeypatch, AIAD_WORKER_DB_PASSWORD="worker-pw", CREDENTIALS_ENCRYPTION_KEY=key)  # noqa: S106
    assert Settings().worker_database_url().password == "worker-pw"  # noqa: S105


@pytest.mark.req("REQ-068")
def test_req068_worker_loads_both_db_roles_without_session_secret_and_api_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = base64.b64encode(bytes(range(32))).decode()
    _stage_env(
        monkeypatch,
        AIAD_WORKER_DB_PASSWORD="worker-pw",  # noqa: S106
        AIAD_APP_DB_PASSWORD="app-pw",  # noqa: S106
        CREDENTIALS_ENCRYPTION_KEY=key,
    )
    settings = Settings()
    assert settings.database_url().password == "app-pw"  # noqa: S105
    assert settings.worker_database_url().password == "worker-pw"  # noqa: S105
    with pytest.raises(ValueError, match="SESSION_SECRET"):
        create_app(settings)


@pytest.mark.req("REQ-009")
def test_req_009_reconcile_max_delete_percent_defaults_to_20_and_reads_the_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings(aiad_env="dev").reconcile_max_delete_percent == 20
    monkeypatch.setenv("RECONCILE_MAX_DELETE_PERCENT", "50")
    assert Settings(aiad_env="dev").reconcile_max_delete_percent == 50


@pytest.mark.req("REQ-009")
@pytest.mark.parametrize("value", [0, 101])
def test_req_009_reconcile_max_delete_percent_outside_1_to_100_is_rejected(value: int) -> None:
    with pytest.raises(ValidationError, match="reconcile_max_delete_percent"):
        Settings(aiad_env="dev", reconcile_max_delete_percent=value)
