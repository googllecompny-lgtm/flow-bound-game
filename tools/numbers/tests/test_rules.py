"""The sanity rules: each must fire on the mistake it is for, with its reason, and stay quiet otherwise."""

from fractions import Fraction

import sample
from conftest import codes, find
from movenumbers import loader, rules
from movenumbers.model import WARNING


def light(column, value):
    return sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, column, value))


def heavy(column, value):
    return sample.csv_with(heavy=sample.set_cell(sample.HEAVY_LINE, column, value))


def dash(column, value):
    return sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, column, value))


def test_todays_numbers_give_one_warning(check_project):
    checked = check_project()
    assert codes(checked) == ["dash-too-fast"]
    assert checked.findings[0].level == WARNING


# ---- Negative numbers ------------------------------------------------------------------------

def test_negative_time_is_a_warning_with_its_reason(check_project):
    checked = check_project(csv=heavy("StartupTime", "-0.48"))
    found = find(checked, "negative")
    assert len(found) == 1 and found[0].level == WARNING
    assert (found[0].row, found[0].column, found[0].line) == ("HeavyShot", "StartupTime", 3)
    assert "negative (-0.48)" in found[0].message and "shortest wind-up, 0.01 s" in found[0].message
    assert "plan-timing" not in codes(checked)  # not reported twice
    assert checked.errors == 0


def test_every_negative_column_has_a_reason(check_project):
    for column in sample.FIELDS:
        if column in rules.SIGNED_COLUMNS:
            continue
        found = find(check_project(csv=light(column, "-1")), "negative")
        assert [f.column for f in found] == [column]
        assert "typing mistake" not in found[0].message, column  # a specific reason, not the general one


def test_negative_muzzle_offsets_are_allowed(check_project):
    line = sample.LIGHT_LINE
    for column in ("MuzzleForward", "MuzzleRight", "MuzzleUp"):
        line = sample.set_cell(line, column, "-22")
    assert "negative" not in codes(check_project(csv=sample.csv_with(light=line)))


# ---- The plan's timing ranges ----------------------------------------------------------------

def test_light_timings_outside_the_plan(check_project):
    found = find(check_project(csv=light("StartupTime", "0.09")), "plan-timing")
    assert [(f.row, f.column) for f in found] == [("LightShot", "StartupTime")]
    assert "90 ms" in found[0].message and "100 to 170 ms" in found[0].message
    found = find(check_project(csv=light("RecoveryTime", "0.31")), "plan-timing")
    assert [(f.row, f.column) for f in found] == [("LightShot", "RecoveryTime")]
    assert "200 to 300 ms" in found[0].message


def test_limits_of_the_plan_ranges_are_inside(check_project):
    for column, value in (("StartupTime", "0.1"), ("StartupTime", "0.17"), ("RecoveryTime", "0.2"),
                          ("RecoveryTime", "0.3")):
        assert "plan-timing" not in codes(check_project(csv=light(column, value))), (column, value)


def test_heavy_timings_outside_the_plan(check_project):
    found = find(check_project(csv=heavy("StartupTime", "0.7")), "plan-timing")
    assert [(f.row, f.column) for f in found] == [("HeavyShot", "StartupTime")]
    assert "330 to 670 ms" in found[0].message
    found = find(check_project(csv=heavy("RecoveryTime", "0.24")), "plan-timing")
    assert [(f.row, f.column) for f in found] == [("HeavyShot", "RecoveryTime")]
    assert "recovers for longer" in found[0].message


def test_ranges_are_read_from_the_plan(check_project, make_project):
    plan = sample.PLAN.replace("100 to 170 ms", "80 to 120 ms")
    found = find(check_project(plan=plan), "plan-timing")
    assert len(found) == 1 and "80 to 120 ms" in found[0].message   # 130 ms is now outside
    inputs = loader.load(make_project(plan="# Plan\n\nNothing about timings.\n"))
    assert inputs.plan.light_startup == (100, 170) and "light_startup" in inputs.plan.not_found


def test_rows_that_are_neither_light_nor_heavy_have_no_plan_range(check_project):
    checked = check_project(csv=sample.csv_with(extra="QuickJab,0.02,0.05,1,1,3000,5,0,500,0,0,0,0,0,0,0,0"))
    assert "plan-timing" not in codes(checked)


# ---- Shots -----------------------------------------------------------------------------------

def test_shot_removed_before_its_range(check_project):
    # 6000 cm at 400 cm/s would take 15 s; the code removes a shot after 10 s, at 40 m.
    found = find(check_project(csv=light("ProjectileSpeed", "400")), "range-not-reached")
    assert [(f.row, f.column) for f in found] == [("LightShot", "MaxRange")]
    assert "60 m" in found[0].message and "after 10 s" in found[0].message and "after 40 m" in found[0].message


def test_shot_that_outlives_its_range(check_project):
    # 300 cm at 5200 cm/s would take 0.058 s; the code keeps a shot for at least 0.1 s, 5.2 m.
    found = find(check_project(csv=light("MaxRange", "300")), "range-overshoot")
    assert len(found) == 1 and "5.2 m" in found[0].message and "3 m" in found[0].message


def test_range_reached_exactly_is_fine(check_project):
    checked = check_project(csv=light("MaxRange", "52000"))   # exactly 10 s of flight
    assert "range-not-reached" not in codes(checked) and "range-overshoot" not in codes(checked)


def test_values_below_what_the_code_allows(check_project):
    found = find(check_project(csv=light("ProjectileSpeed", "50")), "below-code-minimum")
    assert [f.column for f in found] == ["ProjectileSpeed"] and "100 cm/s" in found[0].message
    found = find(check_project(csv=light("ProjectileRadius", "1")), "below-code-minimum")
    assert [f.column for f in found] == ["ProjectileRadius"] and "2 cm" in found[0].message
    found = find(check_project(csv=dash("DashDuration", "0.01")), "below-code-minimum")
    assert [f.column for f in found] == ["DashDuration"] and "0.05 s" in found[0].message


# ---- Pushback and hit-stun -------------------------------------------------------------------

def test_slide_longer_than_stun(check_project):
    found = find(check_project(csv=light("PushbackDuration", "0.3")), "slide-longer-than-stun")
    assert len(found) == 1 and found[0].row == "LightShot"
    assert "300 ms" in found[0].message and "140 ms" in found[0].message


def test_stun_longer_than_slide_is_normal(check_project):
    assert "slide-longer-than-stun" not in codes(check_project())


def test_slide_that_never_happens(check_project):
    found = find(check_project(csv=light("PushbackDuration", "0")), "slide-never-happens")
    assert len(found) == 1 and "45 cm" in found[0].message and "0.01 s" in found[0].message


def test_stun_lock(check_project):
    # Light shot: wind-up 0.13 + recovery 0.24 = 0.37 s between hits. A stun of 0.4 s never ends.
    found = find(check_project(csv=light("HitStunTime", "0.4")), "stun-lock")
    assert len(found) == 1 and "400 ms" in found[0].message and "370 ms" in found[0].message
    assert "stun-lock" not in codes(check_project(csv=light("HitStunTime", "0.36")))


# ---- Dash ------------------------------------------------------------------------------------

def test_dash_limit_is_the_smoothing_distance_per_round_trip(make_project):
    inputs = loader.load(make_project())
    assert rules.dash_limit(inputs) == (Fraction(150, 1000), 256, Fraction(5120, 3))  # 1706.67 cm/s


def test_dash_too_fast(check_project):
    found = find(check_project(), "dash-too-fast")
    assert len(found) == 1 and found[0].row == "Dash"
    message = found[0].message
    assert "2600 cm/s" in message and "390 cm" in message and "150 ms" in message and "256 cm" in message
    assert "384 cm" in message and "1707 cm/s" in message and "Rule of thumb" in message


def test_dash_at_the_limit_is_fine(check_project):
    assert "dash-too-fast" not in codes(check_project(csv=dash("DashDistance", "340")))    # 1700 cm/s
    assert "dash-too-fast" in codes(check_project(csv=dash("DashDistance", "342")))        # 1710 cm/s


def test_dash_limit_follows_the_code_and_the_plan(check_project):
    character = sample.CHARACTER.replace("JumpMaxCount = 2;", "JumpMaxCount = 2;\n\tMove->NetworkMaxSmoothUpdateDistance = 400.f;")
    assert "dash-too-fast" not in codes(check_project(character=character))   # 390 cm is now inside 400 cm
    notes = sample.NOTES.replace("60 to 75 ms", "40 to 45 ms")
    assert "dash-too-fast" not in codes(check_project(engineering_notes=notes))  # 2600 x 0.09 = 234 cm


# ---- Energy ----------------------------------------------------------------------------------

def test_cost_a_full_bar_cannot_pay(check_project):
    found = find(check_project(csv=heavy("EnergyCost", "101")), "cost-above-full-bar")
    assert len(found) == 1 and "101" in found[0].message and "100" in found[0].message
    assert "cost-above-full-bar" not in codes(check_project(csv=heavy("EnergyCost", "100")))


# ---- Inputs the tool could not read ----------------------------------------------------------

def test_number_that_can_no_longer_be_read_is_reported(check_project):
    effects = sample.EFFECTS.replace("const float EnergyRegenPerSecond = 12.f;", "const float EnergyRegenPerSecond = BaseRegen * 2.f;")
    found = find(check_project(effects=effects), "stale-number")
    assert len(found) == 1 and "BaseRegen * 2.f" in found[0].message and "used 12" in found[0].message


def test_missing_optional_file_is_reported(check_project):
    found = find(check_project(character=None), "input-missing")
    assert len(found) == 1 and "SpikeCharacter.cpp" in found[0].message


def test_regeneration_that_is_no_longer_rate_times_period_is_reported(check_project):
    effects = sample.EFFECTS.replace("FScalableFloat(EnergyRegenPerSecond * EnergyRegenPeriod)", "FScalableFloat(1.5f)")
    found = find(check_project(effects=effects), "regen-formula")
    assert len(found) == 1 and found[0].level == WARNING and "energy numbers may be wrong" in found[0].message
    assert find(check_project(), "regen-formula") == []
