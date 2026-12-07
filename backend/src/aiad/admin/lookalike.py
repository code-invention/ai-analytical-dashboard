"""Look-alike names for the Review clients screen (AIAD-375, REQ-093, OQ-54 a)."""

import re

# Longest endings first, so "GmbH & Co. KG" wins over "KG". The ending must follow a space or comma.
_LEGAL_FORM = re.compile(
    r"(?:^|[\s,])(?:gmbh\s*&\s*co\.?\s*kg|&\s*co\.?\s*kg|&\s*co\.?|gmbh|mbh|ag|kg|se|ug|ohg"
    r"|e\.\s*k\.?|ltd\.?|inc\.?|llc)\s*$"
)


def normalise(name: str) -> str:
    """Case fold, drop one trailing legal form, then drop whitespace and punctuation."""
    folded = name.casefold().strip()
    stripped = _LEGAL_FORM.sub("", folded, count=1)
    # A name that is only a legal form keeps it, so it does not become an empty key.
    kept = stripped if any(c.isalnum() for c in stripped) else folded
    return "".join(c for c in kept if c.isalnum())
