"""Reads a few facts out of C++ source text without compiling it.

This is pattern matching on text, not a C++ parser. It understands the plain
shapes the spike uses (a struct of UPROPERTY fields, a function that fills rows
with literal numbers, constants written as literals) and says so when it meets
something it does not understand, instead of guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Dict, List, Optional, Tuple


class CppReadError(Exception):
    """The source text does not have the shape the tool needs."""


# --------------------------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------------------------

def strip_comments(text: str) -> str:
    """Blank out // and /* */ comments.

    Every line break and every string literal is kept, so line numbers in the
    result are the line numbers of the file.
    """
    out: List[str] = []
    i = 0
    n = len(text)
    state = "code"  # code | line | block | string | char
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if ch == '"':
                state = "string"
            elif ch == "'":
                state = "char"
            out.append(ch)
            i += 1
        elif state == "line":
            if ch == "\n":
                state = "code"
                out.append(ch)
            else:
                out.append(" ")
            i += 1
        elif state == "block":
            if ch == "*" and nxt == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if ch == "\n" else " ")
            i += 1
        else:  # inside a string or character literal
            quote = '"' if state == "string" else "'"
            if ch == "\\" and i + 1 < n:
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            if ch == quote or ch == "\n":  # a line break ends a literal that was never closed
                state = "code"
            out.append(ch)
            i += 1
    return "".join(out)


def line_number(text: str, offset: int) -> int:
    """1-based line of a character offset."""
    return text.count("\n", 0, offset) + 1


def _skip_literal(text: str, i: int) -> int:
    """text[i] is a quote character. Returns the index just past the closing quote."""
    quote = text[i]
    i += 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == quote or ch == "\n":
            return i + 1
        i += 1
    return n


def find_matching(text: str, open_index: int, open_ch: str = "{", close_ch: str = "}") -> int:
    """Index of the bracket that closes the one at open_index. Brackets inside literals do not count."""
    depth = 0
    i = open_index
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "\"'":
            i = _skip_literal(text, i)
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise CppReadError("a '%s' on line %d is never closed" % (open_ch, line_number(text, open_index)))


@dataclass(frozen=True)
class Block:
    """The text between a pair of braces."""

    body: str
    start: int  # offset of the body in the text it was cut from
    line: int   # line of the opening brace


def find_block(stripped: str, header_pattern: str) -> Optional[Block]:
    """The first brace block that follows a match of header_pattern.

    A match that is followed by ';' before any '{' is a declaration or a call,
    not a definition, and is skipped. header_pattern must stop before the
    parameter list of a function.
    """
    for match in re.finditer(header_pattern, stripped):
        i = match.end()
        depth = 0
        n = len(stripped)
        while i < n:
            ch = stripped[i]
            if ch in "\"'":
                i = _skip_literal(stripped, i)
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == ";" and depth == 0:
                break
            elif ch == "}" and depth == 0:
                break
            elif ch == "{" and depth == 0:
                end = find_matching(stripped, i)
                return Block(stripped[i + 1:end], i + 1, line_number(stripped, i))
            i += 1
    return None


_NUMBER = re.compile(r"^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")
_SUFFIX = re.compile(r"(?<=[0-9.])(?:[fF]|[uUlL]{1,3})$")


def parse_number(text: str) -> Optional[Fraction]:
    """A C++ number literal such as 0.13f, 6.f, .5f, 620 or -1e-3f, as an exact fraction.

    Returns None for anything else (a name, an expression, a hexadecimal number).
    """
    cleaned = text.strip()
    while len(cleaned) >= 2 and cleaned[0] == "(" and cleaned[-1] == ")":
        cleaned = cleaned[1:-1].strip()
    cleaned = _SUFFIX.sub("", cleaned)
    if not _NUMBER.match(cleaned):
        return None
    try:
        return Fraction(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        return None


# --------------------------------------------------------------------------------------------
# The row struct
# --------------------------------------------------------------------------------------------

FLOAT_TYPES = frozenset({"float", "double"})
INT_TYPES = frozenset({
    "int", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64",
    "short", "long", "unsigned",
})

_SKIP_STATEMENT = re.compile(
    r"^(?:using|typedef|friend|static|enum|struct|class|union|template|virtual|explicit|inline|"
    r"constexpr|operator|return|namespace)\b"
)
_IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
_MACRO_WITH_ARGS = frozenset({
    "GENERATED_BODY", "GENERATED_USTRUCT_BODY", "GENERATED_UCLASS_BODY",
    "UPROPERTY", "UFUNCTION", "UE_DEPRECATED", "UMETA",
})


@dataclass(frozen=True)
class Field:
    """One data member of the row struct."""

    name: str
    cpp_type: str
    kind: str                     # "float", "int", "bool" or "other"
    default: Optional[Fraction]   # the initialiser, when it is a plain number
    default_text: str
    line: int
    reflected: bool               # True when the member has a UPROPERTY line


def _split_declaration(statement: str) -> Tuple[str, str]:
    """Splits 'float X = 0.f' into ('float X', '0.f'). Also understands 'float X{0.f}'."""
    depth_angle = depth_paren = depth_brace = 0
    i = 0
    n = len(statement)
    while i < n:
        ch = statement[i]
        if ch in "\"'":
            i = _skip_literal(statement, i)
            continue
        if ch == "<":
            depth_angle += 1
        elif ch == ">":
            depth_angle = max(0, depth_angle - 1)
        elif ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren -= 1
        elif ch == "{":
            if depth_paren == 0 and depth_brace == 0 and depth_angle == 0:
                end = find_matching(statement, i)
                return statement[:i].strip(), statement[i + 1:end].strip()
            depth_brace += 1
        elif ch == "}":
            depth_brace -= 1
        elif ch == "=" and depth_angle == 0 and depth_paren == 0 and depth_brace == 0:
            return statement[:i].strip(), statement[i + 1:].strip()
        i += 1
    return statement.strip(), ""


def _classify_type(cpp_type: str, bit_width: Optional[int]) -> str:
    words = [w for w in re.split(r"\s+", cpp_type.strip()) if w not in ("const", "mutable", "volatile")]
    plain = " ".join(words)
    if bit_width == 1 or plain == "bool":
        return "bool"
    if plain in FLOAT_TYPES:
        return "float"
    if plain in INT_TYPES or all(w in INT_TYPES or w in ("signed",) for w in words):
        return "int"
    return "other"


def _parse_member(statement: str) -> Optional[Tuple[str, str, str, str]]:
    """Returns (type, name, kind, initialiser text) for a data member, or None for anything else."""
    text = " ".join(statement.split())
    if not text or _SKIP_STATEMENT.match(text):
        return None
    left, init = _split_declaration(text)
    if "(" in left or ")" in left:
        return None  # a function declaration
    bit_width: Optional[int] = None
    bit = re.search(r"\s*:\s*([0-9]+)\s*$", left)
    if bit and "::" not in left[bit.start():]:
        bit_width = int(bit.group(1))
        left = left[:bit.start()].strip()
    left = re.sub(r"\s*\[[^\]]*\]\s*$", "", left)  # a fixed-size array: keep the name
    match = re.match(r"^(?P<type>.+?)\s*\b(?P<name>[A-Za-z_]\w*)$", left, re.S)
    if not match:
        return None
    cpp_type = match.group("type").strip()
    if not cpp_type or not re.match(r"^[\w:<>,\s\*&]+$", cpp_type):
        return None
    return cpp_type, match.group("name"), _classify_type(cpp_type, bit_width), init


def read_struct_fields(header_text: str, struct_name: str) -> List[Field]:
    """Every data member of a struct, in the order written.

    Members with a UPROPERTY line are marked ``reflected``: only those are
    visible to Unreal's data-table import.
    """
    stripped = strip_comments(header_text)
    block = find_block(stripped, r"\bstruct\b[^;{}()]*?\b" + re.escape(struct_name) + r"\b")
    if block is None:
        raise CppReadError("no definition of struct %s was found" % struct_name)
    # Preprocessor lines hold no members. Blank them, keeping every offset.
    body = re.sub(r"(?m)^[ \t]*#[^\n]*", lambda m: " " * len(m.group(0)), block.body)

    fields: List[Field] = []
    i = 0
    n = len(body)
    reflected = False
    while i < n:
        if body[i].isspace():
            i += 1
            continue
        word = _IDENTIFIER.match(body, i)
        if word:
            name = word.group(0)
            after = word.end()
            while after < n and body[after].isspace():
                after += 1
            if name in _MACRO_WITH_ARGS and after < n and body[after] == "(":
                i = find_matching(body, after, "(", ")") + 1
                reflected = name == "UPROPERTY"
                continue
            if name in ("public", "protected", "private") and body[after:after + 1] == ":" \
                    and body[after:after + 2] != "::":
                i = after + 1
                continue
        # One statement: up to ';', or to the closing brace of an inline function body.
        start = i
        depth_paren = depth_brace = 0
        is_function = False
        end: Optional[int] = None
        while i < n:
            ch = body[i]
            if ch in "\"'":
                i = _skip_literal(body, i)
                continue
            if ch == "(":
                depth_paren += 1
            elif ch == ")":
                depth_paren -= 1
            elif ch == "{":
                if depth_brace == 0 and depth_paren == 0:
                    is_function = ")" in body[start:i]
                depth_brace += 1
            elif ch == "}":
                depth_brace -= 1
                if depth_brace == 0 and depth_paren == 0 and is_function:
                    i += 1
                    break
            elif ch == ";" and depth_paren == 0 and depth_brace == 0:
                end = i
                i += 1
                break
            i += 1
        if end is not None and not is_function:
            parsed = _parse_member(body[start:end])
            if parsed is not None:
                cpp_type, name, kind, init = parsed
                name_offset = start + body[start:end].rfind(name)
                fields.append(Field(
                    name=name,
                    cpp_type=cpp_type,
                    kind=kind,
                    default=parse_number(init) if init else None,
                    default_text=init,
                    line=line_number(stripped, block.start + name_offset),
                    reflected=reflected,
                ))
        reflected = False
    return fields


# --------------------------------------------------------------------------------------------
# The built-in copy of the table
# --------------------------------------------------------------------------------------------

@dataclass
class FallbackRows:
    """The rows a C++ function adds to the table, as far as they could be read."""

    found: bool = False
    line: Optional[int] = None
    #: row name -> {field: value}, holding only the fields the function sets.
    rows: Dict[str, Dict[str, Fraction]] = field(default_factory=dict)
    order: List[str] = field(default_factory=list)
    #: plain-language notes on statements that could not be read.
    unreadable: List[str] = field(default_factory=list)


def _split_statements(body: str) -> List[Tuple[str, int]]:
    """Statements of a function body, split at ';' outside parentheses, with their offsets."""
    statements: List[Tuple[str, int]] = []
    start = 0
    depth = 0
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if ch in "\"'":
            i = _skip_literal(body, i)
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == ";" and depth <= 0:
            statements.append((body[start:i], start))
            start = i + 1
            depth = 0
        i += 1
    if body[start:].strip():
        statements.append((body[start:], start))
    return statements


def read_fallback_rows(cpp_text: str, function_name: str, struct_name: str) -> FallbackRows:
    """Reads rows built as 'Struct Var; Var.Field = number; Table->AddRow(TEXT("Name"), Var);'."""
    stripped = strip_comments(cpp_text)
    block = find_block(stripped, r"\b" + re.escape(function_name) + r"\b(?=\s*\()")
    result = FallbackRows()
    if block is None:
        return result
    result.found = True
    result.line = block.line

    declaration = re.compile(r"^(?:const\s+)?" + re.escape(struct_name) + r"\s+([A-Za-z_]\w*)$")
    assignment = re.compile(r"^([A-Za-z_]\w*)\s*\.\s*([A-Za-z_]\w*)\s*=\s*(.+)$", re.S)
    add_row = re.compile(r"\bAddRow\s*\((.+),\s*([A-Za-z_]\w*)\s*\)$", re.S)
    variables: Dict[str, Dict[str, Fraction]] = {}

    for raw, offset in _split_statements(block.body):
        statement = " ".join(raw.split())
        if not statement:
            continue
        line = line_number(stripped, block.start + offset + (len(raw) - len(raw.lstrip())))
        match = declaration.match(statement)
        if match:
            variables[match.group(1)] = {}
            continue
        match = assignment.match(statement)
        if match and match.group(1) in variables:
            value = parse_number(match.group(3))
            if value is None:
                result.unreadable.append(
                    "line %d: %s.%s is set to '%s', which is not a plain number"
                    % (line, match.group(1), match.group(2), match.group(3).strip()))
            else:
                variables[match.group(1)][match.group(2)] = value
            continue
        match = add_row.search(statement)
        if match and match.group(2) in variables:
            name = re.search(r'"((?:[^"\\]|\\.)*)"', match.group(1))
            if name is None:
                result.unreadable.append("line %d: the row name is not written as text in quotes" % line)
            elif name.group(1) in result.rows:
                result.unreadable.append("line %d: the row '%s' is added twice" % (line, name.group(1)))
            else:
                result.rows[name.group(1)] = dict(variables[match.group(2)])
                result.order.append(name.group(1))
            continue
        shown = statement if len(statement) <= 60 else statement[:57] + "..."
        result.unreadable.append("line %d: '%s' was not understood" % (line, shown))
    return result


# --------------------------------------------------------------------------------------------
# Single values
# --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Found:
    """What a search for one number found."""

    status: str                     # "found", "not-a-number" or "missing"
    value: Optional[Fraction] = None
    line: Optional[int] = None
    text: str = ""


def find_number(stripped: str, pattern: str, flags: int = 0) -> Found:
    """The number captured by group 1 of the first match of pattern that is a plain number."""
    seen_other: Optional[Found] = None
    for match in re.finditer(pattern, stripped, flags):
        text = match.group(1).strip()
        value = parse_number(text)
        line = line_number(stripped, match.start(1))
        if value is not None:
            return Found("found", value, line, text)
        if seen_other is None:
            seen_other = Found("not-a-number", None, line, text)
    return seen_other if seen_other is not None else Found("missing")


def find_row_names(stripped: str) -> List[Tuple[str, int]]:
    """Row names the code asks for, written as MoveRowName = TEXT("Name"), with their lines."""
    pattern = r'\bMoveRowName\s*=\s*(?:FName\s*\(\s*)?(?:TEXT\s*\(\s*)?"((?:[^"\\]|\\.)*)"'
    return [(m.group(1), line_number(stripped, m.start(1))) for m in re.finditer(pattern, stripped)]


def read_ini_value(text: str, section: str, key: str) -> Optional[str]:
    """The last value of key in an Unreal .ini section, or None. Section and key ignore case."""
    current: Optional[str] = None
    value: Optional[str] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in ";#":
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip().lower()
            continue
        if current == section.lower() and "=" in line:
            name, _, rest = line.partition("=")
            if name.strip().lstrip("+-.!").strip().lower() == key.lower():
                value = rest.strip()
    return value
