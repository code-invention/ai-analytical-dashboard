from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

from aiad.sync.credentials import parse_key

OWNER_DB_ROLE = "aiad_owner"
APP_DB_ROLE = "aiad_app"
WORKER_DB_ROLE = "aiad_worker"


class Settings(BaseSettings):
    """Environment-driven settings. Names follow docs/architecture.md section 12."""

    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)

    aiad_env: Literal["dev", "staging", "production"]
    log_level: str = "INFO"
    # Business hours (Europe/Berlin) that a backfill avoids when it can (OQ-14).
    backfill_quiet_hours: str = Field("08:00-18:00", pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")
    sync_poll_interval_minutes: int = Field(60, ge=1)
    # A reconcile that would delete more than this share of an entity's rows stops (AIAD-351).
    reconcile_max_delete_percent: int = Field(20, ge=1, le=100)
    source_quota_share: float = Field(default=0.5, gt=0, le=1)
    database_host: str = "db"
    database_port: int = 5432
    database_name: str = "aiad"
    database_pool_size: int = 5
    worker_concurrency: int = Field(3, ge=2)  # one slot serves only the high lane
    aiad_owner_db_password: SecretStr = SecretStr("")
    aiad_app_db_password: SecretStr = SecretStr("")
    aiad_worker_db_password: SecretStr = SecretStr("")
    credentials_encryption_key: SecretStr = SecretStr("")  # 32 bytes, standard base64
    # Notion OAuth (REQ-096, ADR-009 amendment). One empty value turns the OAuth path off.
    notion_oauth_client_id: str = ""
    notion_oauth_client_secret: SecretStr = SecretStr("")
    notion_oauth_redirect_uri: str = ""
    # The same three names for Asana, Jira and HubSpot (ADR-009, Amendment 2026-12-17).
    asana_oauth_client_id: str = ""
    asana_oauth_client_secret: SecretStr = SecretStr("")
    asana_oauth_redirect_uri: str = ""
    jira_oauth_client_id: str = ""
    jira_oauth_client_secret: SecretStr = SecretStr("")
    jira_oauth_redirect_uri: str = ""
    hubspot_oauth_client_id: str = ""
    hubspot_oauth_client_secret: SecretStr = SecretStr("")
    hubspot_oauth_redirect_uri: str = ""
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    entra_redirect_uri: str = ""
    entra_client_secret: SecretStr = SecretStr("")
    session_secret: SecretStr = SecretStr("")  # signs the login-flow cookie and CSRF tokens
    session_absolute_hours: int = 8
    session_idle_minutes: int = Field(60, gt=0)
    ai_provider: Literal["openai", "azure_openai"] | None = None
    openai_base_url: str = ""  # required with AI_PROVIDER=openai; no default host (ADR-005)
    openai_api_key: SecretStr = SecretStr("")
    openai_project_id: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_api_version: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    ai_chat_model: str = ""
    ai_small_model: str = ""
    ai_embedding_model: str = ""
    ai_price_table: str = "{}"
    ai_answer_timeout_seconds: int = Field(30, gt=0)
    ai_max_tool_calls: int = Field(8, gt=0)
    ai_sql_timeout_ms: int = Field(10000, gt=0)
    ai_sql_row_cap: int = Field(5000, gt=0)
    # Provider tokens per minute; the fair-share limiter is off when it is not set (REQ-081).
    ai_provider_tpm_limit: int | None = Field(None, gt=0)
    upload_dir: str = "/var/lib/aiad/uploads"  # volume path; one folder per tenant (REQ-046)
    upload_max_bytes: int = Field(20 * 1024 * 1024, gt=0)
    # Daily retention job (REQ-082, REQ-040): a limit of zero or less would delete everything.
    audit_retention_days: int = Field(365, ge=1)
    chat_retention_days: int = Field(365, ge=1)
    # Verified webhooks (REQ-014): off by default, and always off in Dev. The public URL is the
    # one HubSpot signs, so it comes from here and never from the Host header.
    webhooks_enabled: bool = False
    aiad_public_url: str = ""
    webhook_max_body_bytes: int = Field(256 * 1024, gt=0)
    # Failed-sync alert email (REQ-063, OQ-27). Off while SMTP_HOST, ALERT_EMAIL_TO or
    # ALERT_EMAIL_FROM is empty. A blank SMTP_PORT means the default port of the mode.
    smtp_host: str = ""
    smtp_port: int | None = Field(None, gt=0, le=65535)
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    alert_email_to: str = ""
    alert_email_from: str = ""

    @field_validator("webhooks_enabled", mode="before")
    @classmethod
    def _blank_flag_is_off(cls, value: object) -> object:
        return False if isinstance(value, str) and not value.strip() else value

    @field_validator("ai_provider_tpm_limit", "smtp_port", mode="before")
    @classmethod
    def _blank_number_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _reject_placeholder_secrets(self) -> "Settings":
        """Refuse a secret that starts with '#' (a comment marker read as a value).

        Compose reads `KEY=   # secret` as the value `# secret`. Generated secrets
        (base64 or hex, ADR-009) never start with '#', so a real one that does is refused too.
        Applies in every AIAD_ENV; an empty value stays allowed.
        """
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, SecretStr) and value.get_secret_value().lstrip().startswith("#"):
                raise ValueError(
                    f"{name.upper()} starts with '#': it is a comment placeholder from "
                    ".env.example, not a secret. Set a real value or leave it empty."
                )
        return self

    @model_validator(mode="after")
    def _require_provider_settings(self) -> "Settings":
        if self.ai_provider is None:
            return self
        if self.ai_provider == "openai":
            url_name, url = "OPENAI_BASE_URL", self.openai_base_url
            required = {"OPENAI_API_KEY": self.openai_api_key.get_secret_value()}
        else:
            url_name, url = "AZURE_OPENAI_ENDPOINT", self.azure_openai_endpoint
            required = {
                "AZURE_OPENAI_API_KEY": self.azure_openai_api_key.get_secret_value(),
                "AZURE_OPENAI_API_VERSION": self.azure_openai_api_version,
            }
        required = {url_name: url, **required}
        required["AI_CHAT_MODEL"] = self.ai_chat_model
        required["AI_EMBEDDING_MODEL"] = self.ai_embedding_model
        for name, value in required.items():
            if not value:
                raise ValueError(f"{name} must be set when AI_PROVIDER is {self.ai_provider}")
        if not url.startswith("https://"):
            raise ValueError(f"{url_name} must start with https://")
        return self

    @model_validator(mode="after")
    def _require_valid_credentials_key(self) -> "Settings":
        value = self.credentials_encryption_key.get_secret_value()
        if value:
            parse_key(value)  # refuse to start on a bad key; the message holds no key bytes
        return self

    @model_validator(mode="after")
    def _require_webhook_settings(self) -> "Settings":
        if not self.webhooks_enabled:
            return self
        if self.aiad_env == "dev":
            raise ValueError("WEBHOOKS_ENABLED must be false when AIAD_ENV is dev")
        if not self.credentials_encryption_key.get_secret_value():
            raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be set when WEBHOOKS_ENABLED is true")
        if not self.aiad_public_url.startswith("https://"):
            raise ValueError("AIAD_PUBLIC_URL must start with https:// when WEBHOOKS_ENABLED")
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
        if self.aiad_env != "dev" and not self.aiad_app_db_password.get_secret_value():
            raise ValueError("AIAD_APP_DB_PASSWORD must be set when AIAD_ENV is not dev")
        return self._url(APP_DB_ROLE, self.aiad_app_db_password)

    def owner_database_url(self) -> URL:
        if self.aiad_env != "dev" and not self.aiad_owner_db_password.get_secret_value():
            raise ValueError("AIAD_OWNER_DB_PASSWORD must be set when AIAD_ENV is not dev")
        return self._url(OWNER_DB_ROLE, self.aiad_owner_db_password)

    def worker_database_url(self) -> URL:
        if self.aiad_env != "dev" and not self.aiad_worker_db_password.get_secret_value():
            raise ValueError("AIAD_WORKER_DB_PASSWORD must be set when AIAD_ENV is not dev")
        return self._url(WORKER_DB_ROLE, self.aiad_worker_db_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
