"""One check for a stored or returned link URL (REQ-005, REQ-030, REQ-077)."""

from typing import Any
from urllib.parse import urlsplit

MAX_URL_LENGTH = 2048
_PERSONAL_HOST_SUFFIX = "-my.sharepoint.com"


def safe_url(value: Any) -> str | None:
    """The URL if it is an absolute http(s) URL that is safe to store and show, else None.

    Rejected: another scheme, no host, userinfo, whitespace or control characters, more than
    2048 characters, and any host of a personal OneDrive or SharePoint site (its path holds a
    person's name, whatever the path form).

    Also rejected: a backslash anywhere, a "%" in the host part and a host that is not ASCII.
    A browser reads "\\" as "/", percent-decodes the host and maps some Unicode characters to
    ASCII, so it can open another host than the one that this check reads. An internationalised
    host passes in its ASCII ("xn--") form.
    """
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or len(url) > MAX_URL_LENGTH:
        return None
    if "\\" in url or any(c.isspace() or not c.isprintable() for c in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
        has_userinfo = parts.username is not None or parts.password is not None
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not host or has_userinfo:
        return None
    if "%" in parts.netloc or not host.isascii():
        return None
    if host.rstrip(".").lower().endswith(_PERSONAL_HOST_SUFFIX):
        return None
    return url
