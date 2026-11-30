"""Split page text into chunks for embedding (REQ-021).

Paragraphs are packed up to MAX_CHARS. A longer paragraph is cut on whitespace, and each cut
repeats the last OVERLAP characters so a sentence at the edge keeps its context.
"""

MAX_CHARS = 1500
OVERLAP = 150


def _cut(paragraph: str) -> list[str]:
    parts: list[str] = []
    rest = paragraph
    while len(rest) > MAX_CHARS:
        end = rest.rfind(" ", MAX_CHARS // 2, MAX_CHARS)
        end = end if end > 0 else MAX_CHARS
        parts.append(rest[:end].strip())
        rest = rest[max(end - OVERLAP, 1) :].lstrip()
    parts.append(rest)
    return parts


def chunk_text(text: str) -> list[str]:
    """Return the non-empty chunks of `text` in order; blank text gives none."""
    chunks: list[str] = []
    current = ""
    for line in (p.strip() for p in text.splitlines()):
        for piece in _cut(line) if line else []:
            if current and len(current) + 1 + len(piece) > MAX_CHARS:
                chunks.append(current)
                current = piece
            else:
                current = f"{current}\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks
