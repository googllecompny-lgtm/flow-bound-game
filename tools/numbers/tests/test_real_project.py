"""Checks on the real project files, not on the frozen sample.

These fail when the real inputs change shape, which is the point: when the C++
is rearranged, the patterns in ``movenumbers/loader.py`` need the same change. A
failure here after someone tuned a number in the table means the table has an
error, which the ``validate`` command explains.

No derived number is tested here, because the team tunes the real table.
"""

import pytest

from conftest import REPOSITORY
from movenumbers import checks, loader, paths

pytestmark = pytest.mark.skipif(
    not (REPOSITORY / paths.INPUT_FILES["csv"]).is_file(), reason="the spike project is not in this checkout")


@pytest.fixture(scope="module")
def checked():
    return checks.load_and_run(REPOSITORY)


def test_every_input_file_is_found(checked):
    assert [item.relative for item in checked.inputs.missing_files()] == []


def test_every_number_is_read_from_the_code(checked):
    stale = [fact.key for fact in checked.inputs.stale_facts()]
    assert stale == [], "these patterns in loader.py no longer match the code: %s" % ", ".join(stale)
    assert checked.inputs.plan.not_found == ()
    # Facts the spike's code sets itself must not silently fall back to the engine's default.
    for key in ("capsule_radius", "max_walk_speed", "max_acceleration", "gravity_scale", "jump_z_velocity",
                "air_control", "jump_max_count", "energy_max", "move_speed"):
        assert checked.inputs.fact(key).origin == loader.FROM_CODE, key


def test_yes_no_facts_are_read(checked):
    inputs = checked.inputs
    assert inputs.regen_formula_matches is True
    assert inputs.regen_ticks_on_application is not None
    assert inputs.dash_ignores_gravity is not None


def test_the_row_struct_and_the_built_in_rows_are_read(checked):
    inputs = checked.inputs
    assert inputs.struct_error == "" and len(inputs.reflected_fields()) >= 16
    assert inputs.fallback.found and inputs.fallback.unreadable == []
    assert {row.name for row in inputs.code_row_names} >= {"LightShot", "HeavyShot", "Dash"}


def test_the_real_table_has_no_errors(checked):
    assert checked.errors == 0, "\n".join(f.text() for f in checked.findings)
