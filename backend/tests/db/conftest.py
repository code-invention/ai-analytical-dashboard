import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine
from sqlalchemy.engine import URL, make_url

BACKEND = Path(__file__).resolve().parents[2]


def alembic_config(url: str | None = None) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    if url:
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


INIT_SCRIPT = BACKEND.parent / "deploy" / "db-init" / "01-roles.sh"
# Synthetic passwords for the test roles; the real ones live in the deploy environment.
ROLE_PASSWORD_ENV = {
    f"AIAD_{name}_DB_PASSWORD": f"test-only-{name.lower()}" for name in ("OWNER", "APP", "WORKER")
}


def _run_init_script(admin: URL) -> None:
    """Run deploy/db-init/01-roles.sh as the superuser, as the Postgres entrypoint does."""
    if shutil.which("psql") is None:
        pytest.fail("psql (PostgreSQL client 15+) is needed to run deploy/db-init/01-roles.sh")
    env = {
        **os.environ,
        **ROLE_PASSWORD_ENV,
        "POSTGRES_USER": str(admin.username),
        "POSTGRES_DB": str(admin.database),
        "PGHOST": str(admin.host),
        "PGPORT": str(admin.port or 5432),
        "PGPASSWORD": str(admin.password),
    }
    cmd = ["sh", str(INIT_SCRIPT)]  # fixed repo script, no user input
    try:
        subprocess.run(cmd, env=env, check=True, capture_output=True, text=True)  # noqa: S603, S607
    except subprocess.CalledProcessError as error:
        # psql prints no passwords: they come from the environment, not from the command line.
        pytest.fail(f"01-roles.sh failed ({error.returncode}): {error.stderr}")


@pytest.fixture(scope="module")
def owner_url() -> Iterator[str]:
    """Production path: db-init as the superuser, then Alembic as the non-superuser aiad_owner."""
    raw = os.environ.get("AIAD_TEST_DATABASE_URL")
    if not raw and os.environ.get("CI"):
        pytest.fail("AIAD_TEST_DATABASE_URL must be set in CI")
    if not raw:
        pytest.skip("AIAD_TEST_DATABASE_URL is not set")
    admin = make_url(raw)
    _run_init_script(admin)
    owner = admin.set(username="aiad_owner", password=ROLE_PASSWORD_ENV["AIAD_OWNER_DB_PASSWORD"])
    url = owner.render_as_string(hide_password=False)
    command.upgrade(alembic_config(url), "head")
    yield url


@pytest.fixture(scope="module")
def migrated_url(owner_url: str) -> str:
    """The superuser URL of the migrated database, for connections that use SET ROLE."""
    return os.environ["AIAD_TEST_DATABASE_URL"]


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    """A superuser connection in a transaction that is always rolled back."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()
