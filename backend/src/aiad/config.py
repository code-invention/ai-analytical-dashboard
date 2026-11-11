from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

APP_DB_ROLE = "aiad_app"


class Settings(BaseSettings):
    """Environment-driven settings. Names follow docs/architecture.md section 12."""

    model_config = SettingsConfigDict(extra="ignore")

    aiad_env: str = "dev"
    log_level: str = "INFO"
    database_host: str = "db"
    database_port: int = 5432
    database_name: str = "aiad"
    database_pool_size: int = 5
    aiad_app_db_password: SecretStr = SecretStr("")

    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=APP_DB_ROLE,
            password=self.aiad_app_db_password.get_secret_value() or None,
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
