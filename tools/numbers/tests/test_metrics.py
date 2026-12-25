"""The movement numbers as JSON, and the comparison with the arena's copy of the spike's numbers."""

import copy
import json

import pytest

import sample
from movenumbers import checks, metrics
from test_cli import run

# What the arena's file held on 25 December 2026, shortened to the parts that matter here.
ARENA = {
    "Schema": "movement-metrics",
    "Version": 1,
    "Note": "Starting values copied from the learning spike.",
    "Character": {
        "CapsuleRadius": 38.0, "CapsuleHalfHeight": 92.0, "WalkSpeed": 620.0, "MaxAcceleration": 4200.0,
        "BrakingDecelerationWalking": 3400.0, "GravityScale": 2.0, "JumpZVelocity": 760.0, "JumpMaxCount": 2,
        "AirControl": 0.55,
    },
    "EngineDefaults": {"Note": "Engine values.", "WorldGravityZ": -980.0, "MaxStepHeight": 45.0,
                       "WalkableFloorAngle": 44.765},
    "Camera": {"ArmLength": 330.0},
    "Energy": {"Max": 100.0, "RegenPerSecond": 12.0},
    "Moves": {
        "LightShot": {"StartupTime": 0.13, "ProjectileSpeed": 5200.0},
        "HeavyShot": {"ProjectileGravityScale": 0.25, "MaxRange": 5000.0},
        "Dash": {"DashDistance": 520.0, "DashDuration": 0.2, "EnergyCost": 25.0},
    },
    "ArenaRules": {"WalkTimeMin": 6.0},
    "Sources": {"Moves": "Spike/ArenaSpike/Content/Data/SpikeMoves.csv"},
}


@pytest.fixture
def checked(make_project):
    return checks.load_and_run(make_project())


def statuses(rows):
    return {row.name: row.status for row in rows}


# ---- The numbers as JSON ---------------------------------------------------------------------

def test_metrics_hold_the_inputs_with_their_sources(checked):
    data = metrics.build(checked)
    assert (data["schema"], data["version"], data["units"]) == ("spike-movement-metrics", 1, "centimetres, seconds")
    jump = data["inputs"]["jump_z_velocity"]
    assert jump == {"value": 760, "unit": "cm/s", "what": "Jump launch speed", "source": "SpikeCharacter.cpp, line 15"}
    assert data["inputs"]["gravity_z"]["source"] == "engine default (not set in DefaultEngine.ini)"
    assert data["inputs"]["air_control"]["value"] == 0.55


def test_metrics_hold_the_derived_numbers(checked):
    derived = metrics.build(checked)["derived"]
    assert derived["gravity"] == 1960
    assert derived["jump_height"] == pytest.approx(147.346939)            # 760^2 / 3920
    assert derived["air_time"] == pytest.approx(0.77551)                  # 1520 / 1960
    assert derived["double_jump_height"] == pytest.approx(294.693878)
    assert derived["flat_jump"] == pytest.approx(480.816327)              # 620 x 0.77551
    assert derived["flat_double_jump_second_before_landing"] == pytest.approx(961.632653)
    assert derived["flat_double_jump_second_at_top"] == pytest.approx(820.804812)
    assert (derived["body_width"], derived["body_height"], derived["jump_count"]) == (76, 184, 2)


def test_metrics_hold_the_dash(checked):
    assert metrics.build(checked)["dashes"] == [{
        "row": "Dash", "distance": 520, "duration": 0.2, "speed": 2600, "times_walk_speed": 4.193548,
        "energy_cost": 25, "per_full_bar": 4, "back_to_back_from_full_bar": 4, "level_in_the_air": True}]


def test_metrics_are_valid_json_and_state_their_formulas(checked):
    text = metrics.to_json(metrics.build(checked))
    data = json.loads(text)
    assert text.endswith("}\n") and data["formulas"]["jump_height"] == "jump height = JumpZVelocity squared / (2 x gravity)"
    assert "Nothing was measured" in data["note"]


def test_metrics_with_one_jump_only(make_project):
    single = checks.load_and_run(make_project(character=sample.CHARACTER.replace("JumpMaxCount = 2;", "JumpMaxCount = 1;")))
    derived = metrics.build(single)["derived"]
    assert derived["double_jump_height"] is None and derived["flat_double_jump_second_at_top"] is None


# ---- The comparison --------------------------------------------------------------------------

def test_a_copy_that_matches(checked):
    rows = metrics.compare(checked, ARENA)
    found = statuses(rows)
    assert found["Character.JumpZVelocity"] == "same" and found["Moves.Dash.DashDuration"] == "same"
    assert found["EngineDefaults.WalkableFloorAngle"] == "not compared"
    assert found["Camera.ArmLength"] == "not compared"
    assert metrics.count(rows, "different") == 0 and metrics.count(rows, "missing in the spike") == 0
    assert metrics.count(rows, "same") == 20
    # Notes and the arena's own design rules are not numbers of the spike.
    assert not any(name.startswith(("ArenaRules", "Sources", "Schema")) or name.endswith("Note") for name in found)


def test_a_copy_that_has_drifted(checked):
    arena = copy.deepcopy(ARENA)
    arena["Character"]["JumpZVelocity"] = 800.0
    arena["Moves"]["Dash"]["DashDistance"] = 500
    rows = metrics.compare(checked, arena)
    different = [row for row in rows if row.status == "different"]
    assert [(row.name, row.arena, row.spike) for row in different] == [
        ("Character.JumpZVelocity", 800.0, 760), ("Moves.Dash.DashDistance", 500, 520)]
    assert different[0].source == "SpikeCharacter.cpp, line 15" and different[1].source == "SpikeMoves.csv, line 4"


def test_numbers_the_spike_no_longer_has(checked):
    arena = copy.deepcopy(ARENA)
    arena["Moves"]["Guard"] = {"EnergyCost": 5.0}
    arena["Moves"]["Dash"]["Cooldown"] = 1.0
    found = statuses(metrics.compare(checked, arena))
    assert found["Moves.Guard.EnergyCost"] == "missing in the spike"
    assert found["Moves.Dash.Cooldown"] == "missing in the spike"


def test_text_where_a_number_should_be_is_a_difference(checked):
    arena = copy.deepcopy(ARENA)
    arena["Energy"]["Max"] = True
    assert statuses(metrics.compare(checked, arena))["Energy.Max"] == "different"


# ---- The command -----------------------------------------------------------------------------

def test_metrics_command_prints_json(make_project):
    code, text = run("metrics", "--root", make_project())
    assert code == 0 and json.loads(text)["derived"]["jump_height"] == pytest.approx(147.346939)


def test_compare_command(make_project, tmp_path):
    root = make_project()
    same = tmp_path / "same.json"
    same.write_text(json.dumps(ARENA), encoding="utf-8")
    code, text = run("metrics", "--root", root, "--compare", same)
    assert code == 0
    assert "Result: 20 numbers compared, 20 the same, 0 different, 0 not in the spike, 2 not compared." in text

    arena = copy.deepcopy(ARENA)
    arena["Character"]["GravityScale"] = 1.0
    drifted = tmp_path / "drifted.json"
    drifted.write_text(json.dumps(arena), encoding="utf-8")
    code, text = run("metrics", "--root", root, "--compare", drifted)
    assert code == 1 and "DIFFERENT" in text and "Character.GravityScale" in text
    assert "1 different" in text and "no longer matches the spike" in text


def test_compare_command_uses_the_arena_file_of_the_repository_by_default(make_project):
    root = make_project()
    code, text = run("metrics", "--root", root, "--compare")
    assert code == 2 and "Nothing was compared" in text and "movement_metrics.json" in text
    target = root / "Art" / "Arena" / "movement_metrics.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(ARENA), encoding="utf-8")
    code, text = run("metrics", "--root", root, "--compare")
    assert code == 0 and text.startswith("Compared Art/Arena/movement_metrics.json with the spike")


def test_compare_command_with_a_file_that_is_not_json(make_project, tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    code, text = run("metrics", "--root", make_project(), "--compare", broken)
    assert code == 2 and "is not valid JSON" in text


def test_metrics_command_refuses_a_broken_table(make_project):
    root = make_project(csv=sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "DashDistance", "far")))
    code, text = run("metrics", "--root", root)
    assert code == 1 and "The movement numbers were not worked out: the move table has 1 error." in text
