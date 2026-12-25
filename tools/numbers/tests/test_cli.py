"""The commands as a person runs them: output, exit codes and options."""

import io
import subprocess
import sys

import sample
from conftest import TOOL_DIR
from movenumbers import cli

LAUNCHER = TOOL_DIR / "moves.py"


def run(*arguments):
    """Runs a command in this process. Returns (exit code, text printed)."""
    args = cli.build_parser().parse_args([str(a) for a in arguments])
    out = io.StringIO()
    return args.run(args, out), out.getvalue()


def launch(*arguments):
    """Runs the launcher script as a separate program, the way the README says."""
    return subprocess.run([sys.executable, str(LAUNCHER)] + [str(a) for a in arguments],
                          capture_output=True, text=True, timeout=60)


# ---- validate --------------------------------------------------------------------------------

def test_validate_good_table(make_project):
    code, text = run("validate", "--root", make_project())
    assert code == 0
    assert "Rows read   3: LightShot, HeavyShot, Dash" in text
    assert "(16 fields)" in text
    assert "Result: 0 errors, 1 warning, 0 notes. The table can be used." in text


def test_validate_broken_table_exits_with_1(make_project):
    root = make_project(csv=sample.csv_with(heavy=sample.set_cell(sample.HEAVY_LINE, "Damage", "fast")))
    code, text = run("validate", "--root", root)
    assert code == 1
    assert "Errors (fix these before a play test)" in text
    assert "line 3, HeavyShot, column Damage: 'fast' is not a number" in text
    assert "Result: 1 error, 1 warning, 0 notes. The table is broken" in text


def test_validate_strict_fails_on_warnings(make_project):
    root = make_project()
    assert run("validate", "--root", root)[0] == 0
    code, text = run("validate", "--root", root, "--strict")
    assert code == 1 and "--strict treats warnings as failures" in text
    quiet = make_project(csv=sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "DashDistance", "340")),
                         move_fallback=sample.MOVE_FALLBACK.replace("DashDistance = 520.f", "DashDistance = 340.f"))
    code, text = run("validate", "--root", quiet, "--strict")
    assert code == 0 and "Result: 0 errors, 0 warnings, 0 notes. The table can be used." in text


def test_validate_another_copy_of_the_table(make_project, tmp_path):
    root = make_project()
    copy = tmp_path / "scratch.csv"
    copy.write_text(sample.CSV.replace("HeavyShot,", "HeavyShot,,"), encoding="utf-8")
    code, text = run("validate", "--root", root, "--csv", copy)
    assert code == 1 and "scratch.csv" in text and "the row has 18 cells but the header has 17 columns" in text


def test_validate_another_copy_of_the_header(make_project, tmp_path):
    root = make_project()
    header = tmp_path / "SpikeMoveData.h"
    header.write_text(sample.MOVE_STRUCT.replace(
        "\tFVector GetMuzzleOffset()", "\tUPROPERTY(EditAnywhere)\n\tfloat GuardDamage = 0.f;\n\n\tFVector GetMuzzleOffset()"),
        encoding="utf-8")
    code, text = run("validate", "--root", root, "--header", header)
    assert code == 1 and "(17 fields)" in text and "column GuardDamage: the column is missing" in text


def test_validate_missing_table(make_project):
    code, text = run("validate", "--root", make_project(csv=None))
    assert code == 1 and "the move table was not found" in text


def test_launcher_runs_from_another_folder(make_project, tmp_path):
    result = subprocess.run([sys.executable, str(LAUNCHER), "validate", "--root", str(make_project())],
                            capture_output=True, text=True, timeout=60, cwd=str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "Result: 0 errors, 1 warning, 0 notes." in result.stdout


def test_package_runs_as_a_module(make_project):
    result = subprocess.run([sys.executable, "-m", "movenumbers", "validate", "--root", str(make_project())],
                            capture_output=True, text=True, timeout=60, cwd=str(TOOL_DIR))
    assert result.returncode == 0, result.stderr


def test_unknown_command_is_a_usage_error():
    result = launch("frobnicate")
    assert result.returncode == 2 and "usage" in result.stderr.lower()
