"""The reviewed list of access test messages (REQ-090).

English, ASD-STE100. One message per failure class, plus the pass sentence. A message holds
only the source and entity display names: no secret, no source ID, no status code. The message
of a refused read also names the permissions that the source lists in its answer (AIAD-539).
"""

from aiad.sync.access_check import AccessCheck, FailureClass

# Source API name -> (display name, what the Admin copies from the source).
SOURCES: dict[str, tuple[str, str]] = {
    "moco": ("MOCO", "key"),
    "jira": ("Jira", "API token"),
    "teamos": ("Notion", "token"),
    "hubspot": ("HubSpot", "token"),
    "asana": ("Asana", "token"),
}

PASSED = "{source} accepted the {credential}. AIAD can read {readable}."
FAILED: dict[FailureClass, str] = {
    "access_rejected": (
        "{source} did not accept the {credential}. Copy the whole {credential} again from {source}."
    ),
    "permission_missing": (
        "The {credential} works, but it cannot read {entity}. "
        "Use an account {credential} with read access."
    ),
    "address_not_found": (
        "AIAD cannot find {source} at this address. Check the address and test again."
    ),
    "rate_limited": (
        "{source} limits how many requests AIAD can send. Wait a few minutes and test again."
    ),
    "unreachable": (
        "AIAD cannot connect to {source}. Check that {source} is online and try again "
        "in a few minutes."
    ),
    "timeout": "{source} did not answer in time. Try again in a few minutes.",
    "not_a_database": (
        "The ID of {entity} is a page, not a database. Copy the ID of the database and test again."
    ),
}

# A refused read whose answer lists permission names (AIAD-539). The Admin cannot give a
# permission of a sign-in in the app: IT Operations sets it where the sign-in is registered.
PERMISSION_NAMED = (
    "The {credential} works, but it cannot read {entity}. "
    "{source} asks for the {noun} {scopes}. Contact IT Operations."
)


# Failure classes of a pasted TeamOS database link (AIAD-371).
LINK_FAILURES: dict[str, str] = {
    "not_notion_link": (
        "This is not a Notion link. Copy the link of the projects database from Notion."
    ),
    "not_a_database": (
        "This link opens a page, not a database. "
        "Open the projects database in Notion and copy its link."
    ),
    "not_readable": (
        "AIAD cannot read this database. Share it with the AIAD connection in Notion and try again."
    ),
    "access_rejected": (
        "Notion did not accept the saved token. "
        "Copy a new token from Notion and connect Notion again."
    ),
    "excluded_page": (
        "This database is under a page on the excluded list. "
        "Choose another database or change the excluded pages."
    ),
}


def _join(names: tuple[str, ...]) -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def message_for(source: str, check: AccessCheck) -> str:
    if check.failure_class == ACCESS_ENDED:
        return ACCESS_ENDED_MESSAGES[source]
    name, credential = SOURCES[source]
    if check.ok:
        return PASSED.format(source=name, credential=credential, readable=_join(check.readable))
    assert check.failure_class is not None  # noqa: S101 - a failed check always has a class
    entity = check.entity or "this data"
    if check.failure_class == "permission_missing" and check.scopes:
        noun = "permission" if len(check.scopes) == 1 else "permissions"
        return PERMISSION_NAMED.format(
            source=name, credential=credential, entity=entity, noun=noun, scopes=_join(check.scopes)
        )
    return FAILED[check.failure_class].format(source=name, credential=credential, entity=entity)


# Failure classes of a stored sync error (a class name, never an error text).
# Only a class that names its cause is mapped; HTTPStatusError (any other status) is not.
RUN_FAILURE_CLASSES: dict[str, FailureClass] = {
    "RateLimitedError": "rate_limited",
    "SourceAccessRejected": "access_rejected",
}
CLEANUP_STOPPED = "cleanup_stopped"
CLEANUP_STOPPED_MESSAGE = (
    "AIAD stopped a cleanup because it would delete many records. An Admin must confirm it."
)
GENERAL_FAILURE = "sync_failed"
ACCESS_ENDED = "access_ended"
GENERAL_FAILURE_MESSAGE = (
    "The last sync failed. Try again later. If it fails again, contact IT Operations."
)


# Fixed text of ADR-009 item 5 and REQ-096: Notion ends the access, the Admin connects it again.
ACCESS_ENDED_MESSAGE = "The Notion access ended. Connect Notion again."
# By API source name (REQ-096, REQ-097, REQ-099).
ACCESS_ENDED_MESSAGES: dict[str, str] = {
    "teamos": ACCESS_ENDED_MESSAGE,
    "asana": "The Asana access ended. Connect Asana again.",
    "jira": "The Jira access ended. Connect Jira again.",
    "hubspot": "The HubSpot access ended. Connect HubSpot again.",
}


# A sign-in has no token or key to copy (AIAD-528). The access test names what the source refuses.
SIGN_IN_REFUSED = (
    '{source} refused a request of AIAD. Open "Manage" and select "Test again" to see the cause.'
)


def run_failure(source: str, error: str | None, *, signed_in: bool = False) -> tuple[str, str]:
    """The failure class and message of a failed run, from its stored error class name.

    `signed_in` says that the stored access of the source comes from a sign-in (OAuth).
    """
    if error == "SourceAccessEnded" and source in SOURCES:
        return ACCESS_ENDED, ACCESS_ENDED_MESSAGES.get(source, ACCESS_ENDED_MESSAGE)
    if error == "MassDeleteStopped":
        return CLEANUP_STOPPED, CLEANUP_STOPPED_MESSAGE
    failure_class = RUN_FAILURE_CLASSES.get(error or "")
    if failure_class is None or source not in SOURCES:
        return GENERAL_FAILURE, GENERAL_FAILURE_MESSAGE
    name, credential = SOURCES[source]
    if signed_in and failure_class == "access_rejected":
        return failure_class, SIGN_IN_REFUSED.format(source=name)
    return failure_class, FAILED[failure_class].format(
        source=name, credential=credential, entity="this data"
    )
