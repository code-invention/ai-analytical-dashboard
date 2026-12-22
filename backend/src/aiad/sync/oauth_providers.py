"""The provider table of the OAuth module (ADR-009, Amendment 2026-12-17, item 1).

One frozen entry for each provider. This file is the only place with a provider name, a provider
host or a provider fact: the rest of the OAuth code reads an entry and has no provider branch.
A new provider is one new entry and its three settings.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

# The key under which a stored token set keeps the account ID that a provider sends (REQ-077).
ACCOUNT_KEY = "bot_id"


@dataclass(frozen=True)
class OAuthProvider:
    source: str  # the stored source name; also the prefix of the three settings
    api_name: str  # the name in the API path
    authorize_url: str
    token_url: str
    client_auth: Literal["basic", "body"]  # where the client ID and secret go
    body_encoding: Literal["json", "form"]
    scopes: tuple[str, ...] = ()
    authorize_params: Mapping[str, str] = field(default_factory=dict)
    pkce: bool = False
    revoke_url: str | None = None
    # The token that the revoke call takes on "Remove access". Asana rejects an access token.
    revoke_token: Literal["access_token", "refresh_token"] = "access_token"  # noqa: S105 - a name
    # Whether AIAD revokes the old grant after a replacement by a new sign-in. A provider task sets
    # False when its check shows that the revoke ends the new access too (item 10 of the ADR).
    revoke_on_replace: bool = True
    # The name and the place in the provider settings that the Admin sees in a warning.
    label: str = ""
    connection_place: str = ""
    # The only response field kept besides the tokens (an account ID, not a person).
    account_field: str | None = None
    # False until the provider task confirms each (C) value; the sign-in stays closed until then.
    # Exceptions: Asana (ADR-009, note of 2026-12-17) and HubSpot (ADR-009, note of 2026-12-22).
    enabled: bool = False


PROVIDERS: Mapping[str, OAuthProvider] = {
    p.source: p
    for p in (
        OAuthProvider(
            source="notion",
            api_name="teamos",
            authorize_url="https://api.notion.com/v1/oauth/authorize",
            token_url="https://api.notion.com/v1/oauth/token",  # noqa: S106 - a URL
            client_auth="basic",
            body_encoding="json",
            authorize_params={"owner": "user"},
            revoke_url="https://api.notion.com/v1/oauth/revoke",
            label="Notion",
            connection_place="in Notion under Settings, then Connections",
            account_field="bot_id",
            enabled=True,
        ),
        OAuthProvider(
            source="asana",
            api_name="asana",
            authorize_url="https://app.asana.com/-/oauth_authorize",
            token_url="https://app.asana.com/-/oauth_token",  # noqa: S106 - a URL
            client_auth="body",
            body_encoding="form",
            scopes=("workspaces:read", "projects:read", "tasks:read"),
            pkce=True,
            revoke_url="https://app.asana.com/-/oauth_revoke",
            revoke_token="refresh_token",  # noqa: S106 - a name
            label="Asana",
            connection_place="in Asana under Settings, then Integrations",
            # Open for the check with the registered app on Dev (AIAD-503); False again if it fails.
            enabled=True,
        ),
        # (C) values: AIAD-507 (Jira) confirms, then enables.
        # AIAD-505 (HubSpot) checks them after the flag.
        # Jira and HubSpot: PKCE False and no revoke call until those tasks confirm them.
        OAuthProvider(
            source="jira",
            api_name="jira",
            authorize_url="https://auth.atlassian.com/authorize",
            token_url="https://auth.atlassian.com/oauth/token",  # noqa: S106 - a URL
            client_auth="body",
            body_encoding="json",
            scopes=(
                "read:jira-work",
                "read:jira-user",
                "read:board-scope:jira-software",
                "read:sprint:jira-software",
                "read:project:jira",
                "offline_access",
            ),
            authorize_params={"audience": "api.atlassian.com", "prompt": "consent"},
            label="Jira",
            connection_place="in your Atlassian account under Connected apps",
        ),
        OAuthProvider(
            source="hubspot",
            api_name="hubspot",
            authorize_url="https://app.hubspot.com/oauth/authorize",
            token_url="https://api.hubapi.com/oauth/v3/token",  # noqa: S106 - a URL
            client_auth="body",
            body_encoding="form",
            scopes=(
                "oauth",
                "crm.objects.owners.read",
                "crm.objects.companies.read",
                "crm.objects.deals.read",
            ),
            label="HubSpot",
            connection_place="in HubSpot under Settings, then Integrations, then Connected apps",
            # Open for the check with the registered app on Dev (AIAD-505); False again if it fails.
            enabled=True,
        ),
    )
}


def provider_for(source: str) -> OAuthProvider:
    try:
        return PROVIDERS[source]
    except KeyError:
        raise ValueError("no OAuth provider for this source") from None
