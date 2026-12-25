"""The schema check: every way the table can be broken must be reported, and a good table must pass."""

from fractions import Fraction

import pytest

import sample
from conftest import codes, find
from movenumbers import schema
from movenumbers.model import ERROR, NOTE, WARNING


# ---- A good table ----------------------------------------------------------------------------

def test_good_table_has_no_schema_findings(check_project):
    checked = check_project()
    assert checked.errors == 0
    assert [f.code for f in checked.findings] == ["dash-too-fast"]  # the one sanity warning of today's numbers
    assert [row.name for row in checked.table.rows] == ["LightShot", "HeavyShot", "Dash"]
    assert checked.table.columns == sample.FIELDS


def test_values_are_exact(check_project):
    table = check_project().table
    assert table.row("LightShot").get("StartupTime") == Fraction(13, 100)
    assert table.row("heavyshot").get("ProjectileGravityScale") == Fraction(1, 4)  # names ignore case
    assert table.row("Dash").get("DashDuration") == Fraction(1, 5)
    assert table.row("Nobody") is None


# ---- Columns ---------------------------------------------------------------------------------

def test_missing_column(check_project):
    header = sample.HEADER_CELLS.replace(",HitStunTime", "")
    rows = [",".join(c for i, c in enumerate(line.split(",")) if i != sample.FIELDS.index("HitStunTime") + 1)
            for line in (sample.LIGHT_LINE, sample.HEAVY_LINE, sample.DASH_LINE)]
    checked = check_project(csv="\n".join([header] + rows) + "\n")
    missing = find(checked, "missing-column")
    assert len(missing) == 1 and missing[0].level == ERROR and missing[0].column == "HitStunTime"
    assert "default (0)" in missing[0].message
    assert checked.errors == 1


def test_extra_column(check_project):
    checked = check_project(csv=sample.csv_with(
        header=sample.HEADER_CELLS + ",Cooldown", light=sample.LIGHT_LINE + ",1",
        heavy=sample.HEAVY_LINE + ",2", dash=sample.DASH_LINE + ",3"))
    unknown = find(checked, "unknown-column")
    assert len(unknown) == 1 and unknown[0].level == ERROR and unknown[0].column == "Cooldown"
    assert "FSpikeMoveRow" in unknown[0].message and "ignore" in unknown[0].message
    assert checked.errors == 1


def test_misspelled_column_gets_a_suggestion(check_project):
    checked = check_project(csv=sample.CSV.replace("StartupTime", "StartUpTimes"))
    assert "Did you mean StartupTime?" in find(checked, "unknown-column")[0].message
    assert [f.column for f in find(checked, "missing-column")] == ["StartupTime"]


def test_duplicate_column(check_project):
    checked = check_project(csv=sample.CSV.replace(",RecoveryTime,", ",StartupTime,"))
    assert [f.column for f in find(checked, "duplicate-column")] == ["StartupTime"]
    assert [f.column for f in find(checked, "missing-column")] == ["RecoveryTime"]


def test_column_without_a_name(check_project):
    checked = check_project(csv=sample.CSV.replace(",Damage,", ",,"))
    assert len(find(checked, "column-without-name")) == 1
    assert [f.column for f in find(checked, "missing-column")] == ["Damage"]


def test_column_names_ignore_case_and_spaces_as_unreal_does(check_project):
    checked = check_project(csv=sample.CSV.replace("StartupTime", "startup time"))
    assert checked.errors == 0
    assert codes(checked, NOTE) == ["column-spelling"]
    assert checked.table.row("LightShot").get("StartupTime") == Fraction(13, 100)


def test_column_order_does_not_matter(check_project):
    def swap(line):
        cells = line.split(",")
        cells[1], cells[2] = cells[2], cells[1]
        return ",".join(cells)

    checked = check_project(csv="\n".join(swap(line) for line in sample.CSV.splitlines()) + "\n")
    assert checked.errors == 0
    assert checked.table.row("LightShot").get("RecoveryTime") == Fraction(24, 100)


# ---- The first header cell and the header line ---------------------------------------------------

def test_first_header_cell_other_than_the_export_form_is_a_warning(check_project):
    checked = check_project(csv=sample.CSV.replace("---,", "Name,", 1))
    found = find(checked, "name-column-header")
    assert len(found) == 1 and found[0].level == WARNING and "'Name'" in found[0].message
    assert checked.errors == 0 and len(checked.table.rows) == 3


def test_first_header_cell_that_names_a_field_is_an_error(check_project):
    # The name column was deleted: Unreal would take the StartupTime values as row names.
    lines = [line.split(",", 1)[1] for line in sample.CSV.splitlines()]
    checked = check_project(csv="\n".join(lines) + "\n")
    assert codes(checked) == ["no-name-column"]         # one clear error, and no noise after it
    assert checked.findings[0].level == ERROR and "StartupTime" in checked.findings[0].message


def test_header_line_missing(check_project):
    checked = check_project(csv="\n".join((sample.LIGHT_LINE, sample.HEAVY_LINE, sample.DASH_LINE)) + "\n")
    assert codes(checked) == ["no-header"]
    assert "---,StartupTime" in checked.findings[0].message


def test_semicolons_instead_of_commas(check_project):
    checked = check_project(csv=sample.CSV.replace(",", ";"))
    assert codes(checked) == ["no-header"]
    assert "semicolons" in checked.findings[0].message


# ---- Values ----------------------------------------------------------------------------------

def test_text_in_a_number_cell(check_project):
    checked = check_project(csv=sample.csv_with(heavy=sample.set_cell(sample.HEAVY_LINE, "Damage", "fast")))
    found = find(checked, "not-a-number")
    assert len(found) == 1
    assert (found[0].level, found[0].row, found[0].column, found[0].line) == (ERROR, "HeavyShot", "Damage", 3)
    assert "'fast' is not a number" in found[0].message and "read it as 0" in found[0].message
    assert found[0].text().startswith("line 3, HeavyShot, column Damage: ")
    # The unreadable cell is reported once: no second message about the built-in copy or a sanity rule.
    assert checked.errors == 1 and codes(checked) == ["not-a-number", "dash-too-fast"]


@pytest.mark.parametrize("cell, expected", [
    ("", "the cell is empty"),
    ("0.13s", "read it as 0.13"),
    ("0.13f", "read it as 0.13"),
    ('"0,13"', "decimal comma"),
    ("1 000", "read it as 1"),
    ("nan", "not a plain number"),
    ("0x10", "not a plain number"),
    ("--5", "read it as 0"),
])
def test_cells_that_are_not_plain_numbers(check_project, cell, expected):
    checked = check_project(csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "StartupTime", cell)))
    found = find(checked, "not-a-number")
    assert len(found) == 1 and expected in found[0].message, found[0].message if found else "no finding"


@pytest.mark.parametrize("cell, value", [
    ("0.13", Fraction(13, 100)), (" 0.13 ", Fraction(13, 100)), ("+6", 6), ("-22", -22), (".5", Fraction(1, 2)),
    ("6.", 6), ("1e3", 1000), ("2.5E-1", Fraction(1, 4)), ("1e-70", 0),
])
def test_plain_numbers(cell, value):
    assert schema.parse_number_cell(cell) == value


@pytest.mark.parametrize("cell", ["", "abc", "0,13", "1 000", "0.13f", "nan", "inf", "0x10", "1e", "--5", "1.2.3"])
def test_not_plain_numbers(cell):
    assert schema.parse_number_cell(cell) is None


def test_number_too_large_to_store(check_project):
    checked = check_project(csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "MaxRange", "1e39")))
    assert [f.column for f in find(checked, "out-of-range")] == ["MaxRange"]


def test_unquoted_decimal_comma_shifts_the_row(check_project):
    checked = check_project(csv=sample.csv_with(light=sample.LIGHT_LINE.replace("0.13", "0,13")))
    found = find(checked, "too-many-cells")
    assert len(found) == 1 and found[0].row == "LightShot" and "decimal comma" in found[0].message
    assert [f.row for f in find(checked, "row-missing-for-code")] == ["LightShot"]
    assert checked.table.row("LightShot") is None


def test_row_with_too_few_cells(check_project):
    checked = check_project(csv=sample.csv_with(dash="Dash,0,0,25"))
    found = find(checked, "too-few-cells")
    assert len(found) == 1 and found[0].row == "Dash" and found[0].level == ERROR
    assert checked.table.row("Dash").get("DashDistance") == 0  # the default, as in Unreal
    assert codes(checked) == ["too-few-cells"]                 # nothing else is said about that row


# ---- Row names -------------------------------------------------------------------------------

def test_duplicate_row_name_ignores_case(check_project):
    checked = check_project(csv=sample.csv_with(extra=sample.LIGHT_LINE.replace("LightShot", "lightshot")))
    found = find(checked, "duplicate-row")
    assert len(found) == 1 and found[0].line == 5 and "lines 2 and 5" in found[0].message
    assert len(checked.table.rows) == 3


def test_row_without_a_name_and_line_of_commas(check_project):
    checked = check_project(csv=sample.csv_with(extra=",0.1,0.2,1,1,1,1,0,1,0,0,0,0,0,0,0,0\n" + "," * 16))
    found = find(checked, "row-without-name")
    assert [f.line for f in found] == [5, 6]
    assert "only empty cells" in found[1].message


def test_row_called_none_is_no_name(check_project):
    checked = check_project(csv=sample.csv_with(extra=sample.DASH_LINE.replace("Dash", "None")))
    assert "no name at all" in find(checked, "row-without-name")[0].message


def test_row_name_with_a_space_is_cleaned(check_project):
    checked = check_project(csv=sample.CSV.replace("LightShot,", "Light Shot,"))
    found = find(checked, "row-name-cleaned")
    assert len(found) == 1 and found[0].level == WARNING
    assert checked.errors == 0 and checked.table.row("LightShot") is not None


def test_row_the_code_asks_for_is_missing(check_project):
    checked = check_project(csv=sample.CSV.replace("HeavyShot,", "BigShot,"))
    missing = find(checked, "row-missing-for-code")
    assert [f.row for f in missing] == ["HeavyShot"] and "SpikeAbility_ProjectileAttack.cpp" in missing[0].message
    assert [f.row for f in find(checked, "row-unused")] == ["BigShot"]


def test_header_only_table(check_project):
    checked = check_project(csv=sample.HEADER_CELLS + "\n")
    assert "no-rows" in codes(checked, ERROR)


# ---- Files that are missing or unreadable --------------------------------------------------------

def test_missing_table_and_missing_header(check_project):
    assert codes(check_project(csv=None)) == ["no-table"]
    assert codes(check_project(move_struct=None)) == ["no-struct"]
    assert codes(check_project(move_struct="struct FOther {};")) == ["no-struct"]


def test_empty_table_file(check_project):
    assert codes(check_project(csv="")) == ["empty-table"]


def test_table_that_is_not_utf8(make_project):
    from movenumbers import checks

    root = make_project()
    (root / sample.FILES["csv"]).write_bytes(sample.CSV.encode("utf-8").replace(b"LightShot", b"Light\xe9Shot"))
    checked = checks.load_and_run(root)
    assert codes(checked) == ["unreadable-table"] and "UTF-8" in checked.findings[0].message


# ---- The struct ------------------------------------------------------------------------------

ADDED_FIELD = "\tUPROPERTY(EditAnywhere)\n\tfloat GuardDamage = 1.5f;\n\n\tFVector GetMuzzleOffset()"


def test_field_added_to_the_struct_needs_a_column(check_project):
    header = sample.MOVE_STRUCT.replace("\tFVector GetMuzzleOffset()", ADDED_FIELD)
    checked = check_project(move_struct=header)
    found = find(checked, "missing-column")
    assert [f.column for f in found] == ["GuardDamage"] and "default (1.5)" in found[0].message
    # And with the column added, the table passes again.
    lines = [line + ",3" for line in sample.CSV.splitlines()]
    lines[0] = sample.HEADER_CELLS + ",GuardDamage"
    assert check_project(move_struct=header, csv="\n".join(lines) + "\n").errors == 0


def test_field_without_uproperty_is_reported(check_project):
    header = sample.MOVE_STRUCT.replace("\tFVector GetMuzzleOffset()", "\tfloat Secret = 0.f;\n\n\tFVector GetMuzzleOffset()")
    checked = check_project(move_struct=header)
    assert [f.level for f in find(checked, "field-not-reflected")] == [WARNING]
    assert checked.errors == 0


def test_whole_number_and_other_fields(check_project):
    header = sample.MOVE_STRUCT.replace(
        "\tFVector GetMuzzleOffset()",
        "\tUPROPERTY(EditAnywhere)\n\tint32 Hits = 1;\n\n\tUPROPERTY(EditAnywhere)\n\tFName Tag;\n\n\tFVector GetMuzzleOffset()")
    lines = [line + ",2,Fire" for line in sample.CSV.splitlines()]
    lines[0] = sample.HEADER_CELLS + ",Hits,Tag"
    lines[1] = sample.LIGHT_LINE + ",2.5,Fire"
    checked = check_project(move_struct=header, csv="\n".join(lines) + "\n")
    assert [(f.row, f.column) for f in find(checked, "not-a-number")] == [("LightShot", "Hits")]
    assert [f.code for f in checked.findings if f.level == NOTE] == ["field-not-number"]
    assert checked.table.row("HeavyShot").get("Hits") == 2


# ---- The built-in copy of the table --------------------------------------------------------------

def test_built_in_copy_equal_to_the_table(check_project):
    assert find(check_project(), "built-in-copy") == []


def test_built_in_copy_differs_in_a_value(check_project):
    checked = check_project(csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "Damage", "8")))
    found = find(checked, "built-in-copy")
    assert len(found) == 1 and found[0].level == WARNING
    assert (found[0].row, found[0].column) == ("LightShot", "Damage")
    assert "table says 8" in found[0].message and "built-in copy says 7" in found[0].message
    assert checked.errors == 0


def test_built_in_copy_uses_the_struct_default_for_fields_it_does_not_set(check_project):
    # The built-in Dash row sets no StartupTime, so it holds the default 0.
    checked = check_project(csv=sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "StartupTime", "0.05")))
    found = find(checked, "built-in-copy")
    assert [(f.row, f.column) for f in found] == [("Dash", "StartupTime")]
    assert "built-in copy says 0 " in found[0].message


def test_built_in_copy_row_differences(check_project):
    checked = check_project(csv=sample.csv_with(extra="Guard,0,0,5,0,0,0,0,0,0,0,0,0,0,0,0,0"))
    assert [f.row for f in find(checked, "built-in-copy")] == ["Guard"]
    shorter = sample.MOVE_FALLBACK.replace('\tMoveTable->AddRow(TEXT("Dash"), Dash);\n', "")
    assert [f.row for f in find(check_project(move_fallback=shorter), "built-in-copy")] == ["Dash"]


def test_built_in_copy_that_cannot_be_read(check_project):
    changed = sample.MOVE_FALLBACK.replace("Dash.DashDistance = 520.f;", "Dash.DashDistance = BaseDash * 2.f;")
    messages = [f.message for f in find(check_project(move_fallback=changed), "built-in-copy")]
    assert any("not a plain number" in message and "not compared" in message for message in messages)
    assert "not found" in find(check_project(move_fallback="void Other() {}\n"), "built-in-copy")[0].message
    assert "not found" in find(check_project(move_fallback=None), "built-in-copy")[0].message


def test_values_equal_as_the_game_stores_them_are_not_a_difference(check_project):
    # 0.1300000001 and 0.13 are the same 32-bit float.
    checked = check_project(csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "StartupTime", "0.1300000001")))
    assert find(checked, "built-in-copy") == []


def test_what_unreal_would_read():
    assert schema.unreal_would_read("fast") == "0"
    assert schema.unreal_would_read(" 12.5 energy") == "12.5"
    assert schema.unreal_would_read("0,13") == "0"
    assert schema.unreal_would_read("inf") is None
