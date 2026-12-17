"""One typed connector config per source (AIAD-271, REQ-010, REQ-001).

The factories and the Admin API (AIAD-155) read `app.connector.config` through `parse_config`.
A bad shape raises `ValueError` before any request. `areas` (MOCO) and `baseUrl` are not API
fields: `areas` is parsed by `parse_areas`, `baseUrl` is read by the factory setup.
"""

from collections.abc import Mapping
from typing import Annotated, Any, Literal, overload

from pydantic import BaseModel, ConfigDict, Field, StrictStr, ValidationError, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.jira.connector import DEFAULT_SPRINT_FIELD
from aiad.connectors.jira.mapping import is_excluded
from aiad.connectors.moco.areas import parse_areas
from aiad.sync.http import CLOUD_ID_RE

# Set by the Manage API (AIAD-381), never by `PUT /{source}`; the scheduler and the job
# handlers stop a paused source. `enabled` does not change, so widget visibility stays.
PAUSED_KEY = "paused"
_PAUSED = text("SELECT config FROM app.connector WHERE source = :s")


async def source_paused(session: AsyncSession, source: str) -> bool:
    """True when the tenant of the session has paused the source (REQ-095)."""
    config = (await session.execute(_PAUSED, {"s": source})).scalar_one_or_none()
    return bool(config and config.get(PAUSED_KEY) is True)


def jira_site_changes(config: Mapping[str, Any], address: str) -> bool:
    """True when `address` is not the Jira site of the stored config (REQ-097).

    The selected projects and the sprint field belong to the stored site address. For another
    site they are not kept: the callback and `PUT /{source}` apply this one rule.
    """
    return config.get("baseUrl") not in (None, address)


class MocoConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    areas: frozenset[str]


class JiraConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    projects: list[StrictStr] = []
    sprintField: StrictStr = DEFAULT_SPRINT_FIELD
    cloudId: StrictStr | None = None  # the Atlassian site of an OAuth access (REQ-097)

    @field_validator("cloudId")
    @classmethod
    def _cloud_id_form(cls, value: str | None) -> str | None:
        if value is not None and not CLOUD_ID_RE.fullmatch(value):
            raise ValueError("invalid cloud ID")
        return value

    @field_validator("projects")
    @classmethod
    def _drop_excluded(cls, keys: list[str]) -> list[str]:
        # TAL is never a valid project key (REQ-004, REQ-010).
        return [key for key in keys if not is_excluded(key)]


class TeamOsConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    projectsDatabaseId: StrictStr | None = None
    # The other projects databases (AIAD-519). The first one stays in projectsDatabaseId.
    moreProjectsDatabaseIds: list[StrictStr] = []
    # The database whose ID builds the client keys. The API sets it when the first projects
    # database changes, so that the reviewed client links stay. Unset: projectsDatabaseId.
    clientKeyDatabaseId: StrictStr | None = None
    clientsDatabaseId: StrictStr | None = None
    clientProperty: StrictStr = "Client"


_DIGITS = r"^[0-9]+$"


class AsanaConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    workspaceGid: StrictStr | None = Field(default=None, pattern=_DIGITS)
    projects: list[Annotated[StrictStr, Field(pattern=_DIGITS)]] = []


SourceConfig = MocoConfig | JiraConfig | TeamOsConfig | AsanaConfig


@overload
def parse_config(source: Literal["moco"], raw: Mapping[str, Any]) -> MocoConfig: ...
@overload
def parse_config(source: Literal["jira"], raw: Mapping[str, Any]) -> JiraConfig: ...
@overload
def parse_config(source: Literal["notion"], raw: Mapping[str, Any]) -> TeamOsConfig: ...
@overload
def parse_config(source: Literal["asana"], raw: Mapping[str, Any]) -> AsanaConfig: ...
@overload
def parse_config(source: str, raw: Mapping[str, Any]) -> SourceConfig: ...
def parse_config(source: str, raw: Mapping[str, Any]) -> SourceConfig:
    """Typed config for a source; ValueError on a bad shape or an unknown source."""
    if source == "moco":
        return MocoConfig(areas=parse_areas(raw))
    model: type[JiraConfig] | type[TeamOsConfig] | type[AsanaConfig]
    if source == "jira":
        model = JiraConfig
    elif source == "notion":
        model = TeamOsConfig
    elif source == "asana":
        model = AsanaConfig
    else:
        raise ValueError("no connector config for this source")
    try:
        return model.model_validate(dict(raw))
    except ValidationError as exc:
        # Field names only: a config value never reaches the message (REQ-070).
        fields = ", ".join(sorted({str(e["loc"][0]) for e in exc.errors() if e["loc"]}))
        raise ValueError(f"invalid {source} config: {fields}") from None
