from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

APP_DB_ROLE = "aiad_app"
WORKER_DB_ROLE = "aiad_worker"


class Settings(BaseSettings):
    """Environment-driven settings. Names follow docs/architecture.md section 12."""

    model_config = SettingsConfigDict(extra="ignore")

    aiad_env: Literal["dev", "staging", "production"]
    log_level: str = "INFO"
    database_host: str = "db"
    database_port: int = 5432
    database_name: str = "aiad"
    database_pool_size: int = 5
    aiad_app_db_password: SecretStr = SecretStr("")
    aiad_worker_db_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def _require_db_password_outside_dev(self) -> "Settings":
        if self.aiad_env != "dev" and not self.aiad_app_db_password.get_secret_value():
            raise ValueError("AIAD_APP_DB_PASSWORD must be set when AIAD_ENV is not dev")
        return self

    def _url(self, role: str, password: SecretStr) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=role,
            password=password.get_secret_value() or None,
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        )

    def database_url(self) -> URL:
        return self._url(APP_DB_ROLE, self.aiad_app_db_password)

    def worker_database_url(self) -> URL:
        if self.aiad_env != "dev" and not self.aiad_worker_db_password.get_secret_value():
            raise ValueError("AIAD_WORKER_DB_PASSWORD must be set when AIAD_ENV is not dev")
        return self._url(WORKER_DB_ROLE, self.aiad_worker_db_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
