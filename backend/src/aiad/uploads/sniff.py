"""Find the real type of an uploaded file from its bytes (REQ-046, REQ-069).

The client file name and MIME type are never trusted. Only CSV (UTF-8 text) and XLSX without
macros pass. Content is data: nothing here executes or evaluates it.
"""

import codecs
import zipfile
from pathlib import Path
from typing import Literal

from openpyxl import load_workbook

Kind = Literal["csv", "xlsx"]
HEAD_BYTES = 64 * 1024
# A zip bomb is small on disk and huge when read: cap the entries and the unpacked size.
MAX_ZIP_ENTRIES = 2000
MAX_UNPACKED_BYTES = 300 * 1024 * 1024
_FOREIGN_MAGIC = (
    b"MZ",
    b"\x7fELF",
    b"%PDF",
    b"\xd0\xcf\x11\xe0",
    b"\x1f\x8b",
    b"Rar!",
    b"7z\xbc\xaf",
)
_ZIP_MAGIC = b"PK\x03\x04"
_TEXT_CONTROL = {9, 10, 13}  # tab, line feed, carriage return


class RejectedFileError(Exception):
    """The file is not an accepted type; the message is safe to show to the user."""


def _is_csv(head: bytes, whole: bool) -> bool:
    if head.startswith(codecs.BOM_UTF8):
        head = head[len(codecs.BOM_UTF8) :]
    if any(b < 32 and b not in _TEXT_CONTROL for b in head) or 127 in head:
        return False
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        decoder.decode(head, final=whole)  # a cut multi-byte character at the end is fine
    except UnicodeDecodeError:
        return False
    return bool(head.strip())


def _check_xlsx(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = {i.filename for i in infos}
            if len(infos) > MAX_ZIP_ENTRIES or sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES:
                raise RejectedFileError("The workbook is too large when unpacked.")
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise RejectedFileError("The file is not an Excel (.xlsx) workbook.")
            if any(
                "vbaproject" in n.lower() or n.lower().startswith("xl/macrosheets/") for n in names
            ):
                raise RejectedFileError("Workbooks with macros are not accepted.")
            if b"macroEnabled" in archive.read("[Content_Types].xml"):
                raise RejectedFileError("Workbooks with macros are not accepted.")
        # Read-only mode streams the sheets and never runs macros (keep_vba stays off).
        # A file object skips openpyxl's check of the file extension; the stored name has none.
        with path.open("rb") as handle:
            load_workbook(handle, read_only=True, data_only=True, keep_vba=False).close()
    except RejectedFileError:
        raise
    except Exception as error:  # a broken zip or XML raises many types; all mean "not valid"
        raise RejectedFileError("The file is not a valid Excel (.xlsx) workbook.") from error


def sniff_file(path: Path, size: int) -> Kind:
    """Return "csv" or "xlsx", or raise RejectedFileError with a user-safe reason."""
    with path.open("rb") as handle:
        head = handle.read(HEAD_BYTES)
    if head.startswith(_ZIP_MAGIC):
        _check_xlsx(path)
        return "xlsx"
    if head.startswith(_FOREIGN_MAGIC) or not _is_csv(head, whole=size <= HEAD_BYTES):
        raise RejectedFileError("Only CSV (UTF-8 text) and XLSX files are accepted.")
    return "csv"
