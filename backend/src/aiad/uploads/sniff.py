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
READ_BYTES = 1024 * 1024
# A zip bomb is small on disk and huge when read: cap the entries, each entry and the total.
# openpyxl parses sharedStrings.xml in the API process, so one entry stays far below the total.
MAX_ZIP_ENTRIES = 2000
MAX_ENTRY_BYTES = 50 * 1024 * 1024
MAX_UNPACKED_BYTES = 100 * 1024 * 1024
_ZIP_MAGIC = b"PK"
# Control characters other than tab, line feed and carriage return; also DEL.
_BAD_BYTES = bytes([*range(0, 9), 11, 12, *range(14, 32), 127])


class RejectedFileError(Exception):
    """The file is not an accepted type; the message is safe to show to the user."""


def _is_csv(path: Path) -> bool:
    """The whole file is UTF-8 text without control characters; read in chunks."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    has_text = False
    first = True
    with path.open("rb") as handle:
        while chunk := handle.read(READ_BYTES):
            if first and chunk.startswith(codecs.BOM_UTF8):
                chunk = chunk[len(codecs.BOM_UTF8) :]
            first = False
            if len(chunk.translate(None, _BAD_BYTES)) != len(chunk):
                return False
            try:
                decoded = decoder.decode(chunk)
            except UnicodeDecodeError:
                return False
            has_text = has_text or bool(decoded.strip())
        try:
            decoder.decode(b"", final=True)  # a cut multi-byte character at the end is bad
        except UnicodeDecodeError:
            return False
    return has_text


def _check_xlsx(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = {i.filename for i in infos}
            if (
                len(infos) > MAX_ZIP_ENTRIES
                or any(i.file_size > MAX_ENTRY_BYTES for i in infos)
                or sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES
            ):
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


def sniff_file(path: Path) -> Kind:
    """Return "csv" or "xlsx", or raise RejectedFileError with a user-safe reason."""
    with path.open("rb") as handle:
        head = handle.read(len(_ZIP_MAGIC))
    if head == _ZIP_MAGIC:
        _check_xlsx(path)
        return "xlsx"
    if not _is_csv(path):
        raise RejectedFileError("Only CSV (UTF-8 text) and XLSX files are accepted.")
    return "csv"
