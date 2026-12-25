"""Schema check: does the move table have the shape the game's code expects?

Every rule mirrors what Unreal's data-table CSV import does with the file. The
rules were read in the Unreal Engine 5.9.0 source (DataTableCSV.cpp,
DataTable.cpp, DataTableUtils.cpp, PropertyNumeric.cpp) on 25 December 2026 and
were not confirmed by running the engine.

Unreal is forgiving in ways that hide mistakes: text in a number cell becomes 0
with no message, a row with one cell too many is dropped, and of two rows with
the same name the second is dropped. The tool reports each of those as an error.
"""

from __future__ import annotations

import difflib
import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

from . import csvtext, fmt, paths
from .cpptext import Field
from .loader import Inputs
from .model import ERROR, FLOAT32_MAX, NOTE, WARNING, Finding, MoveRow, MoveTable, to_float32

#: What Unreal's own CSV export writes in the first header cell.
EXPORT_NAME_CELL = "---"

_PLAIN_NUMBER = re.compile(r"^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")
_LEADING_NUMBER = re.compile(r"^\s*[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_WHOLE_NUMBER = re.compile(r"^[+-]?[0-9]+$")
_BOOL_WORDS = frozenset({"true", "false", "yes", "no", "1", "0"})

NUMBER_KINDS = ("float", "int")


def _to_fraction(text: str) -> Optional[Fraction]:
    """Exact value of a plain decimal. None when it is too large to be worth storing."""
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if value == 0 or value.adjusted() < -60:
        return Fraction(0)          # smaller than anything a 32-bit float can hold
    if value.adjusted() > 60:
        return FLOAT32_MAX * 2      # reported as too large by the caller
    return Fraction(value)


def parse_number_cell(text: str) -> Optional[Fraction]:
    """The value of a cell that holds a plain number such as 0.13, -22, .5 or 1e3; None for anything else.

    Spaces around the number are accepted, because Unreal skips them too.
    """
    cleaned = text.strip(" \t")
    if not _PLAIN_NUMBER.match(cleaned):
        return None
    return _to_fraction(cleaned)


def unreal_would_read(text: str) -> Optional[str]:
    """What Unreal makes of a number cell that is not a plain number, as text; None when that is unclear.

    Unreal turns the cell into a number with the C function atof: it reads the
    longest number at the start of the text and ignores the rest. With no number
    at the start the result is 0. It reports nothing in either case.
    """
    lowered = text.strip().lstrip("+-").lower()
    if lowered.startswith(("inf", "nan", "0x")):
        return None  # atof understands these words on some platforms
    match = _LEADING_NUMBER.match(text)
    if not match:
        return "0"
    value = _to_fraction(match.group(0).strip())
    return fmt.exact(value) if value is not None and abs(value) <= FLOAT32_MAX else None


def _bad_number_message(text: str) -> str:
    shown = text.strip()
    if shown == "":
        return ("the cell is empty. Unreal would read it as 0 and report nothing. "
                "Write 0 if that is what is meant.")
    with_point = shown.replace(",", ".")
    if "," in shown and _PLAIN_NUMBER.match(with_point):
        return ("'%s' is written with a decimal comma. Write %s. Unreal would read it as %s and report nothing."
                % (shown, with_point, unreal_would_read(text) or "something else"))
    reads = unreal_would_read(text)
    if reads is None:
        return "'%s' is not a plain number. What Unreal makes of it depends on the computer." % shown
    return "'%s' is not a number. Unreal would read it as %s and report nothing." % (shown, reads)


def _field_default(field: Field) -> Fraction:
    return field.default if field.default is not None else Fraction(0)


def _default_text(field: Field) -> str:
    if field.default is not None:
        return fmt.exact(field.default)
    return "the default written in the code" if field.default_text else "0"


def check(inputs: Inputs) -> Tuple[MoveTable, List[Finding]]:
    """Checks the table against the row struct. Returns the rows that can be used, and the findings."""
    findings: List[Finding] = []
    table = MoveTable()

    def add(level: str, code: str, message: str, row: Optional[str] = None,
            column: Optional[str] = None, line: Optional[int] = None) -> None:
        findings.append(Finding(level, code, message, row, column, line))

    # ---- The two files that must exist -----------------------------------------------------
    table_file = inputs.files["csv"]
    struct_file = inputs.files["move_struct"]
    if not table_file.exists:
        add(ERROR, "no-table", "the move table was not found at %s. Without it the game uses the copy "
            "of the table that is built into the code." % table_file.relative)
    elif inputs.csv_error:
        add(ERROR, "unreadable-table", "%s: %s" % (table_file.relative, inputs.csv_error))
    if not struct_file.exists:
        add(ERROR, "no-struct", "the header %s was not found, so the columns cannot be checked."
            % struct_file.relative)
    elif inputs.struct_error:
        add(ERROR, "no-struct", "%s: %s." % (struct_file.relative, inputs.struct_error))
    if findings:
        return table, findings

    # ---- The fields of the row struct ------------------------------------------------------
    struct_name = paths.ROW_STRUCT_NAME
    header_name = struct_file.relative.rsplit("/", 1)[-1]
    reflected = [f for f in inputs.struct_fields if f.reflected]
    hidden = [f for f in inputs.struct_fields if not f.reflected]
    if not reflected:
        add(ERROR, "no-fields", "no field with a UPROPERTY line was found in the struct %s (%s), "
            "so the columns cannot be checked." % (struct_name, struct_file.relative))
        return table, findings
    for field in hidden:
        add(WARNING, "field-not-reflected",
            "the field %s (%s, line %d) has no UPROPERTY line. Unreal's table import cannot fill it, "
            "and a column of that name would be ignored." % (field.name, header_name, field.line))
    for field in reflected:
        if field.kind == "other":
            add(NOTE, "field-not-number",
                "the field %s has the type %s. This tool checks that its column exists, not its values."
                % (field.name, field.cpp_type))
    by_lower: Dict[str, Field] = {f.name.lower(): f for f in reflected}
    hidden_lower: Dict[str, Field] = {f.name.lower(): f for f in hidden}

    # ---- The header line -------------------------------------------------------------------
    rows = inputs.csv_rows
    if not rows:
        add(ERROR, "empty-table", "%s holds no text. The game would use the copy of the table that is "
            "built into the code." % table_file.relative)
        return table, findings
    header = rows[0]
    width = len(header.cells)
    names = [csvtext.clean_name(cell) for cell in header.cells]
    name_column_is_field = names[0].lower() in by_lower

    if not any(name.lower() in by_lower for name in names):
        hint = ""
        if width == 1 and (";" in header.cells[0] or "\t" in header.cells[0]):
            hint = " The file seems to separate cells with semicolons or tabs. Unreal needs commas."
        add(ERROR, "no-header", "the first line must be the header, but none of its cells names a field "
            "of %s. Expected: %s,%s.%s"
            % (struct_name, EXPORT_NAME_CELL, ",".join(f.name for f in reflected), hint), line=header.line)
        return table, findings

    if name_column_is_field:
        field = by_lower[names[0].lower()]
        add(ERROR, "no-name-column",
            "the first column must hold the row names, but its header is the field %s. Unreal always "
            "reads the first column as row names, so the %s values would become the names of the rows. "
            "Put back a first column with the header %s and one name in each row."
            % (field.name, field.name, EXPORT_NAME_CELL), line=header.line)
        return table, findings  # every row would be misread; nothing more can be said
    if header.cells[0] != EXPORT_NAME_CELL:
        shown = "empty" if header.cells[0] == "" else "'%s'" % header.cells[0]
        add(WARNING, "name-column-header",
            "the first header cell is %s, not %s. Unreal ignores this cell and reads the first column as "
            "row names all the same, so the table still loads. %s is what Unreal's own export writes."
            % (shown, EXPORT_NAME_CELL, EXPORT_NAME_CELL), line=header.line)

    columns: List[Optional[Field]] = [None]   # the field each cell position fills; None = none
    seen: Dict[str, int] = {}                  # field name -> column number (1-based)
    for index in range(1, width):
        cell = header.cells[index]
        name = names[index]
        number = index + 1
        if csvtext.is_none_name(name):
            add(ERROR, "column-without-name", "column %d has no name in the header. Unreal ignores every "
                "value in it. Name the column or delete it." % number, line=header.line)
            columns.append(None)
            continue
        field = by_lower.get(name.lower())
        if field is None:
            if name.lower() in hidden_lower:
                reason = ("%s has a member of that name, but without a UPROPERTY line, so Unreal cannot fill it"
                          % struct_name)
            else:
                reason = "%s (%s) has no field of that name" % (struct_name, header_name)
                close = difflib.get_close_matches(name, [f.name for f in reflected], n=1, cutoff=0.6)
                if close:
                    reason += ". Did you mean %s?" % close[0]
            if not reason.endswith("?"):
                reason += "."
            add(ERROR, "unknown-column", "unknown column (column %d): %s Unreal would ignore every value in it."
                % (number, reason), column=name, line=header.line)
            columns.append(None)
            continue
        if field.name in seen:
            add(ERROR, "duplicate-column", "the column appears twice (columns %d and %d). Unreal uses the "
                "first and ignores the second." % (seen[field.name], number), column=field.name, line=header.line)
            columns.append(None)
            continue
        seen[field.name] = number
        if cell != field.name:
            add(NOTE, "column-spelling", "the header cell '%s' is read as the field %s, because Unreal ignores "
                "upper and lower case and removes spaces and quotes. Writing it as in the code avoids confusion."
                % (cell, field.name), line=header.line)
        columns.append(field)

    for field in reflected:
        if field.name in seen:
            continue
        add(ERROR, "missing-column", "the column is missing. Unreal would leave %s at its default (%s) in "
            "every row." % (field.name, _default_text(field)), column=field.name, line=header.line)

    table.columns = [f.name for f in reflected if f.kind in NUMBER_KINDS and f.name in seen]

    # ---- The rows --------------------------------------------------------------------------
    if len(rows) == 1:
        add(ERROR, "no-rows", "the table has a header but no moves. The game would use the copy of the "
            "table that is built into the code.")
    first_use: Dict[str, int] = {}
    for row in rows[1:]:
        raw_name = row.cells[0]
        name = csvtext.clean_name(raw_name)
        label = name or None
        count = len(row.cells)
        if count > width:
            add(ERROR, "too-many-cells",
                "the row has %d cells but the header has %d columns. Unreal skips the whole row, so this move "
                "would not exist in the game. Look for a stray comma, or for a decimal comma such as 0,13 "
                "(write 0.13)." % (count, width), row=label, line=row.line)
            continue
        if csvtext.is_none_name(name):
            if all(cell.strip() == "" for cell in row.cells):
                message = "the line holds only empty cells. Unreal reports it as a row without a name. Delete the line."
            elif name == "":
                message = "the row has no name in its first cell. Unreal skips the row."
            else:
                message = "the row is called '%s', which Unreal treats as no name at all. Unreal skips the row." % name
            add(ERROR, "row-without-name", message, line=row.line)
            continue
        if name.lower() in first_use:
            add(ERROR, "duplicate-row", "the row name is used twice (lines %d and %d). Unreal keeps the first "
                "row and skips the second." % (first_use[name.lower()], row.line), row=name, line=row.line)
            continue
        first_use[name.lower()] = row.line
        if raw_name != name:
            add(WARNING, "row-name-cleaned", "the row name is written as '%s'. Unreal removes spaces, quotes, "
                "commas and tabs from names, and stores it as %s." % (raw_name, name), row=name, line=row.line)
        if count < width:
            add(ERROR, "too-few-cells",
                "the row has %d cells but the header has %d columns. Unreal keeps the row and leaves the "
                "fields without a cell at their defaults." % (count, width), row=name, line=row.line)

        move = MoveRow(name=name, line=row.line)
        for field in reflected:
            if field.kind in NUMBER_KINDS:
                move.values[field.name] = _field_default(field)
        for index in range(count, width):
            if columns[index] is not None:
                move.bad_columns.add(columns[index].name)   # no cell for this column in a short row
        for index in range(1, min(count, width)):
            field = columns[index]
            if field is None:
                continue
            text = row.cells[index]
            if field.kind == "float":
                value = parse_number_cell(text)
                if value is None:
                    add(ERROR, "not-a-number", _bad_number_message(text), row=name, column=field.name, line=row.line)
                    move.bad_columns.add(field.name)
                elif abs(value) > FLOAT32_MAX:
                    add(ERROR, "out-of-range", "'%s' is too large for the game to store." % text.strip(),
                        row=name, column=field.name, line=row.line)
                    move.bad_columns.add(field.name)
                else:
                    move.values[field.name] = value
            elif field.kind == "int":
                cleaned = text.strip(" \t")
                if not _WHOLE_NUMBER.match(cleaned):
                    add(ERROR, "not-a-number", "'%s' is not a whole number, which the type %s needs."
                        % (cleaned, field.cpp_type), row=name, column=field.name, line=row.line)
                    move.bad_columns.add(field.name)
                else:
                    move.values[field.name] = Fraction(int(cleaned))
            elif field.kind == "bool":
                if text.strip().lower() not in _BOOL_WORDS:
                    add(ERROR, "not-a-number", "'%s' is not true or false." % text.strip(),
                        row=name, column=field.name, line=row.line)
        table.rows.append(move)

    # ---- Row names the code asks for -------------------------------------------------------
    wanted = {}
    for code_row in inputs.code_row_names:
        wanted.setdefault(code_row.name.lower(), code_row)
    for code_row in wanted.values():
        if table.row(code_row.name) is None:
            add(ERROR, "row-missing-for-code",
                "the code asks for this row (%s, line %d), but the table has no usable row of that name. "
                "The move would do nothing in the game."
                % (code_row.file.rsplit("/", 1)[-1], code_row.line), row=code_row.name)
    if wanted:
        for move in table.rows:
            if move.name.lower() not in wanted:
                add(NOTE, "row-unused", "no ability in the code reads this row.", row=move.name, line=move.line)
    return table, findings


def compare_fallback(inputs: Inputs, table: MoveTable) -> List[Finding]:
    """Differences between the table and the copy of it that is built into the code.

    The two are meant to be equal. The game reads the built-in copy only when the
    file gives it no rows, so a difference does not change a normal play test: each
    is reported as a warning for a programmer to settle.
    """
    findings: List[Finding] = []
    source = inputs.files["move_fallback"]
    short = source.relative.rsplit("/", 1)[-1]
    function = paths.FALLBACK_FUNCTION
    fallback = inputs.fallback

    def add(message: str, row: Optional[str] = None, column: Optional[str] = None) -> None:
        findings.append(Finding(WARNING, "built-in-copy", message, row, column))

    if not source.exists:
        add("%s was not found, so the built-in copy of the table could not be compared." % source.relative)
        return findings
    if not fallback.found:
        add("the function %s was not found in %s, so the built-in copy of the table could not be compared."
            % (function, short))
        return findings
    for problem in fallback.unreadable:
        add("%s, %s: %s. That part of the built-in copy was not compared." % (short, function, problem))

    fields = [f for f in inputs.struct_fields if f.reflected and f.kind in NUMBER_KINDS]
    built_in = {name.lower(): name for name in fallback.order}
    for move in table.rows:
        if move.name.lower() not in built_in:
            add("the table has this row but the built-in copy (%s in %s) does not. If the file were ever "
                "missing, the move would do nothing." % (function, short), row=move.name)
    for name in fallback.order:
        move = table.row(name)
        if move is None:
            add("the built-in copy (%s in %s) has this row but the table does not." % (function, short), row=name)
            continue
        values = fallback.rows[name]
        for field in fields:
            if field.name not in table.columns or field.name in move.bad_columns:
                continue  # already reported as a missing column or an unreadable cell
            in_code = values.get(field.name, _field_default(field))
            in_table = move.get(field.name)
            if to_float32(in_code) != to_float32(in_table):
                add("the table says %s, the built-in copy says %s (%s in %s). The two are meant to be equal; "
                    "a programmer copies the table's value into the code."
                    % (fmt.exact(in_table), fmt.exact(in_code), function, short), row=move.name, column=field.name)
    return findings
