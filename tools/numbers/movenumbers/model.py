"""Small data types shared by the checks, the derived numbers and the report."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, List, Optional, Set

ERROR = "error"
WARNING = "warning"
NOTE = "note"

LEVELS = (ERROR, WARNING, NOTE)


@dataclass(frozen=True)
class Finding:
    """One thing the tool has to say about the table.

    error:   the game would not read the table as written, or a move would not work.
    warning: the table loads, but a number is probably not what the designer meant.
    note:    worth knowing; nothing needs fixing.
    """

    level: str
    code: str
    message: str
    row: Optional[str] = None
    column: Optional[str] = None
    line: Optional[int] = None

    def where(self) -> str:
        parts: List[str] = []
        if self.line is not None:
            parts.append("line %d" % self.line)
        if self.row:
            parts.append(self.row)
        if self.column:
            parts.append("column %s" % self.column)
        return ", ".join(parts)

    def text(self) -> str:
        where = self.where()
        return "%s: %s" % (where, self.message) if where else self.message


@dataclass
class MoveRow:
    """One row of the move table. Values are exact: 0.13 is 13/100, not a rounded binary number."""

    name: str
    line: int
    values: Dict[str, Fraction] = field(default_factory=dict)
    #: Columns whose cell was missing or unreadable in this row. They hold the struct's default.
    bad_columns: Set[str] = field(default_factory=set)

    def get(self, column: str) -> Fraction:
        return self.values.get(column, Fraction(0))

    def number(self, column: str) -> float:
        return float(self.get(column))


@dataclass
class MoveTable:
    """The rows that passed the schema check, and the float columns they hold."""

    columns: List[str] = field(default_factory=list)
    rows: List[MoveRow] = field(default_factory=list)

    def row(self, name: str) -> Optional[MoveRow]:
        for candidate in self.rows:
            if candidate.name.lower() == name.lower():
                return candidate
        return None

    def has_columns(self, *columns: str) -> bool:
        return all(column in self.columns for column in columns)


def count(findings: List[Finding], level: str) -> int:
    return sum(1 for finding in findings if finding.level == level)


# What kind of move a row is. The table has no column for this, so the tool goes by the
# numbers a row uses and, for light and heavy, by the row's name.

def is_shot(row: MoveRow) -> bool:
    """A row is a shot when it has a shot speed, a range or damage."""
    return row.get("ProjectileSpeed") > 0 or row.get("MaxRange") > 0 or row.get("Damage") > 0


def is_dash(row: MoveRow) -> bool:
    """A row is a dash when it has a dash distance or a dash duration."""
    return row.get("DashDistance") > 0 or row.get("DashDuration") > 0


def weight(row: MoveRow) -> Optional[str]:
    """'light' or 'heavy' for rows whose names begin with those words, otherwise None."""
    lowered = row.name.lower()
    if lowered.startswith("light"):
        return "light"
    if lowered.startswith("heavy"):
        return "heavy"
    return None


def to_float32(value: Fraction) -> float:
    """The value as the game stores it: a 32-bit float."""
    import struct

    try:
        return struct.unpack("f", struct.pack("f", float(value)))[0]
    except OverflowError:
        return float("inf") if value > 0 else float("-inf")


#: The largest number a 32-bit float can hold.
FLOAT32_MAX = Fraction(340282346638528859811704183484516925440)
