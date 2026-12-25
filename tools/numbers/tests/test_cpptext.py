"""The C++ reader must find the struct's fields, the built-in rows and single numbers, and say so when it cannot."""

from fractions import Fraction

import sample
from movenumbers import cpptext


def test_strip_comments_keeps_lines_and_strings():
    text = 'int a; // gone\n/* gone\n too */ int b = 1; const char* s = "// kept";\n'
    stripped = cpptext.strip_comments(text)
    assert "gone" not in stripped
    assert '"// kept"' in stripped
    assert stripped.count("\n") == text.count("\n")
    assert cpptext.line_number(stripped, stripped.index("int b")) == 3


def test_parse_number_understands_cpp_literals():
    assert cpptext.parse_number("0.13f") == Fraction(13, 100)
    assert cpptext.parse_number("6.f") == 6
    assert cpptext.parse_number(".5f") == Fraction(1, 2)
    assert cpptext.parse_number("620") == 620
    assert cpptext.parse_number("-1e-3f") == Fraction(-1, 1000)
    assert cpptext.parse_number("(2.f)") == 2
    assert cpptext.parse_number("BaseSpeed * 2") is None
    assert cpptext.parse_number("0x10") is None


def test_struct_fields_are_read_in_order():
    fields = cpptext.read_struct_fields(sample.MOVE_STRUCT, "FSpikeMoveRow")
    assert [field.name for field in fields] == sample.FIELDS
    assert all(field.kind == "float" and field.reflected and field.default == 0 for field in fields)
    assert fields[0].line == 17  # the line of StartupTime in the sample header


def test_a_field_added_to_the_struct_is_found():
    header = sample.MOVE_STRUCT.replace(
        "\tFVector GetMuzzleOffset()",
        "\tUPROPERTY(EditAnywhere)\n\tfloat GuardDamage = 1.5f;\n\n\tFVector GetMuzzleOffset()")
    fields = cpptext.read_struct_fields(header, "FSpikeMoveRow")
    assert fields[-1].name == "GuardDamage"
    assert fields[-1].default == Fraction(3, 2)
    assert len(fields) == len(sample.FIELDS) + 1


def test_member_kinds_and_members_without_uproperty():
    header = """
    struct FRow : public FTableRowBase
    {
        GENERATED_BODY()
        UPROPERTY(EditAnywhere) float Speed = 1.f;
        UPROPERTY(EditAnywhere) int32 Hits = 3;
        UPROPERTY(EditAnywhere) bool bCanCancel = false;
        UPROPERTY(EditAnywhere) FName Tag;
        float Hidden = 2.f;
        static const int32 Version = 1;
        float Twice() const { return Speed * 2.f; }
    };
    """
    fields = {field.name: field for field in cpptext.read_struct_fields(header, "FRow")}
    assert list(fields) == ["Speed", "Hits", "bCanCancel", "Tag", "Hidden"]
    assert [fields[name].kind for name in fields] == ["float", "int", "bool", "other", "float"]
    assert fields["Hidden"].reflected is False and fields["Speed"].reflected is True


def test_missing_struct_is_an_error():
    try:
        cpptext.read_struct_fields("struct FOther {};", "FSpikeMoveRow")
    except cpptext.CppReadError as error:
        assert "FSpikeMoveRow" in str(error)
    else:
        raise AssertionError("expected CppReadError")


def test_built_in_rows_are_read():
    rows = cpptext.read_fallback_rows(sample.MOVE_FALLBACK, "AddBuiltInDefaults", "FSpikeMoveRow")
    assert rows.found and rows.order == ["LightShot", "HeavyShot", "Dash"]
    assert rows.unreadable == []
    assert rows.rows["LightShot"]["StartupTime"] == Fraction(13, 100)
    assert rows.rows["HeavyShot"]["ProjectileGravityScale"] == Fraction(1, 4)
    assert rows.rows["Dash"] == {"EnergyCost": 25, "DashDistance": 520, "DashDuration": Fraction(1, 5)}


def test_built_in_rows_report_what_they_cannot_read():
    text = sample.MOVE_FALLBACK.replace("Dash.DashDistance = 520.f;", "Dash.DashDistance = BaseDash * 2.f;")
    rows = cpptext.read_fallback_rows(text, "AddBuiltInDefaults", "FSpikeMoveRow")
    assert "DashDistance" not in rows.rows["Dash"]
    assert len(rows.unreadable) == 1 and "BaseDash * 2.f" in rows.unreadable[0]


def test_built_in_function_missing():
    rows = cpptext.read_fallback_rows("void Other() {}", "AddBuiltInDefaults", "FSpikeMoveRow")
    assert rows.found is False and rows.rows == {}


def test_find_number_reports_the_line_and_non_numbers():
    stripped = cpptext.strip_comments("a = 1;\nJumpZVelocity = 760.f;\nGravityScale = Base * 2;\n")
    found = cpptext.find_number(stripped, r"\bJumpZVelocity\s*=\s*([^;]+);")
    assert (found.status, found.value, found.line) == ("found", 760, 2)
    assert cpptext.find_number(stripped, r"\bGravityScale\s*=\s*([^;]+);").status == "not-a-number"
    assert cpptext.find_number(stripped, r"\bAirControl\s*=\s*([^;]+);").status == "missing"


def test_row_names_the_code_asks_for():
    stripped = cpptext.strip_comments(sample.ATTACK)
    assert [name for name, _ in cpptext.find_row_names(stripped)] == ["LightShot", "HeavyShot"]


def test_ini_value():
    assert cpptext.read_ini_value(sample.ENGINE_CONFIG, "/Script/OnlineSubsystemUtils.IpNetDriver",
                                  "NetServerMaxTickRate") == "60"
    assert cpptext.read_ini_value(sample.ENGINE_CONFIG, "/Script/Engine.PhysicsSettings", "DefaultGravityZ") is None
