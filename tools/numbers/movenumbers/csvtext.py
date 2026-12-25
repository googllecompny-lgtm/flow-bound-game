"""Reads CSV text the way Unreal Engine's data-table import reads it.

The rules below were taken from reading the Unreal Engine 5.9.0 source
(FCsvParser, FFileHelper::BufferToString and DataTableUtils::MakeValidName) on
25 December 2026. They were not confirmed by running the engine.

  * Cells are separated by commas and rows by line breaks.
  * A cell is quoted only when its first character is a double quote. Inside
    quotes, two double quotes stand for one, and commas and line breaks are text.
  * An empty line gives no row. A line of spaces gives a row with one cell.
  * A comma at the very end of the text is followed by one more, empty, cell.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

#: Characters Unreal removes from row names and column names (INVALID_NAME_CHARACTERS).
INVALID_NAME_CHARACTERS = "\"' ,\n\r\t"


class CsvReadError(Exception):
    """The file cannot be read as text."""


@dataclass(frozen=True)
class CsvRow:
    cells: Tuple[str, ...]
    line: int                  # 1-based line on which the row starts
    quoted: Tuple[bool, ...]   # whether each cell was written in quotes


def decode(data: bytes) -> Tuple[str, str]:
    """Bytes to text, accepting what the engine's file reader accepts.

    Returns the text and a plain description of the encoding.
    """
    if len(data) >= 2 and len(data) % 2 == 0 and data[:2] == b"\xff\xfe":
        return data[2:].decode("utf-16-le", errors="replace"), "UTF-16 with a byte-order mark"
    if len(data) >= 2 and len(data) % 2 == 0 and data[:2] == b"\xfe\xff":
        return data[2:].decode("utf-16-be", errors="replace"), "UTF-16 with a byte-order mark"
    try:
        if data[:3] == b"\xef\xbb\xbf":
            return data[3:].decode("utf-8"), "UTF-8 with a byte-order mark"
        return data.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError as error:
        raise CsvReadError(
            "the file is not UTF-8 text (byte %d cannot be read). Save it as CSV UTF-8." % error.start
        ) from None


def _newline_length(text: str, i: int) -> int:
    if text[i] == "\r":
        return 2 if i + 1 < len(text) and text[i + 1] == "\n" else 1
    return 1 if text[i] == "\n" else 0


def parse_rows(text: str) -> List[CsvRow]:
    """Splits CSV text into rows of cells."""
    rows: List[CsvRow] = []
    i = 0
    n = len(text)
    line = 1
    while i < n:
        newline = _newline_length(text, i)
        if newline:  # an empty line gives no row
            i += newline
            line += 1
            continue
        cells: List[str] = []
        quoted: List[bool] = []
        row_line = line
        row_done = False
        while not row_done:
            buffer: List[str] = []
            in_quotes = i < n and text[i] == '"'
            quoted.append(in_quotes)
            if in_quotes:
                i += 1
            while True:
                if i >= n:
                    row_done = True
                    break
                ch = text[i]
                if in_quotes:
                    if ch == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            buffer.append('"')
                            i += 2
                        else:
                            in_quotes = False
                            i += 1
                        continue
                    newline = _newline_length(text, i)
                    if newline:
                        line += 1
                        buffer.append(text[i:i + newline])
                        i += newline
                    else:
                        buffer.append(ch)
                        i += 1
                    continue
                newline = _newline_length(text, i)
                if newline:
                    i += newline
                    line += 1
                    row_done = True
                    break
                if ch == ",":
                    i += 1
                    break
                buffer.append(ch)  # outside quotes, a quote character is ordinary text
                i += 1
            cells.append("".join(buffer))
        rows.append(CsvRow(tuple(cells), row_line, tuple(quoted)))
    return rows


def clean_name(text: str) -> str:
    """A row or column name as Unreal stores it: the characters it does not allow are removed."""
    return "".join(ch for ch in text if ch not in INVALID_NAME_CHARACTERS)


def same_name(a: str, b: str) -> bool:
    """Unreal compares names without regard to upper and lower case."""
    return a.lower() == b.lower()


def is_none_name(name: str) -> bool:
    """Unreal treats an empty name, and the word None in any case, as no name at all."""
    return name == "" or name.lower() == "none"
