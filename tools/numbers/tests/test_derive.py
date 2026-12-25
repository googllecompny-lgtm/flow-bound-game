"""The derived numbers, checked against arithmetic done by hand on the numbers of 25 December 2026.

Light shot: wind-up 0.13, recovery 0.24, cost 6, damage 7, speed 5200, radius 10, range 6000.
Heavy shot: wind-up 0.48, recovery 0.42, cost 22, damage 19, speed 3400, radius 22, gravity scale 0.25, range 5000.
Dash: 520 cm in 0.2 s, cost 25. Energy: 100, +12 a second. Health 100.
Character: capsule 38 x 92, walking 620, acceleration 4200, gravity scale 2, jump speed 760, two jumps.
"""

import math
from fractions import Fraction as F

import pytest

import sample
from movenumbers import checks, derive


@pytest.fixture
def numbers(make_project):
    checked = checks.load_and_run(make_project())
    return derive.derive(checked.inputs, checked.table)


def derived(make_project, **changed):
    checked = checks.load_and_run(make_project(**changed))
    return derive.derive(checked.inputs, checked.table)


# ---- Which rows are what ---------------------------------------------------------------------

def test_rows_are_sorted_into_shots_and_dashes(numbers):
    assert [shot.name for shot in numbers.shots] == ["LightShot", "HeavyShot"]
    assert [dash.name for dash in numbers.dashes] == ["Dash"]
    assert numbers.by_weight("light").name == "LightShot" and numbers.by_weight("heavy").name == "HeavyShot"
    assert numbers.shot("heavyshot").name == "HeavyShot" and numbers.shot("Nobody") is None


# ---- Damage and energy -----------------------------------------------------------------------

def test_cycle_and_damage_per_second(numbers):
    light, heavy = numbers.shots
    assert light.cycle == F(37, 100)                 # 0.13 + 0.24
    assert heavy.cycle == F(9, 10)                   # 0.48 + 0.42
    assert light.dps == F(700, 37)                   # 7 / 0.37 = 18.92
    assert heavy.dps == F(190, 9)                    # 19 / 0.9 = 21.11
    assert float(light.dps) == pytest.approx(18.9189, abs=1e-4)
    assert float(heavy.dps) == pytest.approx(21.1111, abs=1e-4)


def test_damage_per_energy(numbers):
    light, heavy = numbers.shots
    assert light.damage_per_energy == F(7, 6)        # 1.167
    assert heavy.damage_per_energy == F(19, 22)      # 0.864


def test_energy_bar(numbers):
    bar = numbers.energy
    assert (bar.full, bar.start, bar.regen_per_second, bar.regen_period) == (100, 100, 12, F(1, 10))
    assert bar.regen_step == F(6, 5)                 # 12 x 0.1 = 1.2 energy every 0.1 s
    assert bar.refill_time == F(25, 3)               # 100 / 12 = 8.33 s


def test_how_long_a_full_bar_sustains_the_light_shot(numbers):
    kept = numbers.shots[0].sustain
    # Each cycle costs 6 and regenerates 12 x 0.37 = 4.44: the bar loses 1.56 a shot.
    # Press n is paid while 100 - 1.56 n >= 6, so n <= 60.26: presses 0 to 60 are paid, 61 shots.
    assert (kept.forever, kept.uses) == (False, 61)
    assert kept.seconds == F(2257, 100)              # 61 x 0.37 = 22.57 s
    assert kept.wait_after == F(1, 2)                # then one shot every 6 / 12 s
    assert numbers.shots[0].damage_before_empty == 427   # 61 x 7
    assert numbers.shots[0].sustained_dps == 14      # 7 x 12 / 6


def test_how_long_a_full_bar_sustains_the_heavy_shot(numbers):
    kept = numbers.shots[1].sustain
    # Each cycle costs 22 and regenerates 12 x 0.9 = 10.8: the bar loses 11.2 a shot.
    # Press n is paid while 100 - 11.2 n >= 22, so n <= 6.96: presses 0 to 6 are paid, 7 shots.
    assert (kept.forever, kept.uses) == (False, 7)
    assert kept.seconds == F(63, 10)                 # 7 x 0.9 = 6.3 s
    assert kept.wait_after == F(11, 6)               # 22 / 12 = 1.83 s
    assert numbers.shots[1].damage_before_empty == 133   # 7 x 19
    assert numbers.shots[1].sustained_dps == F(114, 11)  # 19 x 12 / 22 = 10.36


def test_the_sustain_count_is_right_press_by_press():
    # The closed formula against a plain loop, for a spread of costs and intervals.
    for cost in (F(1), F(6), F(22), F(25), F(50), F(100)):
        for interval in (F(1, 5), F(37, 100), F(9, 10), F(2)):
            kept = derive.sustain(F(100), F(12), cost, interval)
            bar, presses = F(100), 0
            while bar >= cost and presses < 10000:
                bar = min(F(100), bar - cost + 12 * interval)
                presses += 1
            if kept.forever:
                assert presses == 10000, (cost, interval)
            else:
                assert kept.uses == presses, (cost, interval)


def test_sustain_edge_cases():
    assert derive.sustain(F(100), F(12), F(0), F(1)).forever                  # free
    assert derive.sustain(F(100), F(12), F(6), F(1, 2)).forever               # regeneration of 6 pays the 6
    never = derive.sustain(F(100), F(12), F(101), F(1))
    assert (never.forever, never.uses, never.seconds) == (False, 0, 0)        # more than a full bar
    dry = derive.sustain(F(100), F(0), F(25), F(1, 5))
    assert (dry.uses, dry.seconds, dry.wait_after) == (4, F(4, 5), None)      # no regeneration at all


def test_hits_and_time_to_bring_100_health_to_zero(numbers):
    light, heavy = numbers.shots
    assert light.hits_to_zero == 15                  # 14 hits leave 2 health
    assert light.energy_to_zero == 90                # 15 x 6
    assert light.time_to_zero == F(531, 100)         # 0.13 + 14 x 0.37 = 5.31 s
    assert heavy.hits_to_zero == 6                   # 5 hits leave 5 health
    assert heavy.energy_to_zero == 132               # 6 x 22, more than one bar
    assert heavy.time_to_zero == F(498, 100)         # 0.48 + 5 x 0.9 = 4.98 s
    assert not light.waits_for_energy and not heavy.waits_for_energy   # regeneration covers the 132


def test_time_to_zero_waits_for_energy_when_the_bar_runs_dry():
    # 2 hits of 50. Cost 60: after the first press 40 is left, 50 a second later; the second press
    # has to wait 1 s for the missing 10 at 10 a second. Last hit at 1 + 1 + 0.5.
    hits, spent, seconds, waited = derive.time_to_zero(F(100), F(50), F(1, 2), F(1), F(60), F(100), F(10))
    assert (hits, spent, seconds, waited) == (2, 120, F(5, 2), True)
    # Without regeneration the second press can never be paid.
    assert derive.time_to_zero(F(100), F(50), F(1, 2), F(1), F(60), F(100), F(0))[2] is None
    # No damage: never.
    assert derive.time_to_zero(F(100), F(0), F(1, 2), F(1), F(6), F(100), F(12)) == (None, None, None, False)
    # Exact multiples are not rounded up: 100 / 25 = 4 hits.
    assert derive.time_to_zero(F(100), F(25), F(0), F(1), F(0), F(100), F(12))[0] == 4


# ---- Flight ----------------------------------------------------------------------------------

def test_travel_times(numbers):
    light, heavy = numbers.shots
    assert [t.distance for t in light.travel] == [500, 1000, 2000, 4000]
    assert [t.seconds for t in light.travel] == [F(5, 52), F(10, 52), F(20, 52), F(40, 52)]   # d / 5200
    assert [round(float(t.seconds) * 1000) for t in light.travel] == [96, 192, 385, 769]
    assert [round(float(t.seconds) * 1000) for t in heavy.travel] == [147, 294, 588, 1176]    # d / 3400
    assert all(t.reachable for t in light.travel + heavy.travel)


def test_what_is_left_for_the_defender(numbers):
    light, heavy = numbers.shots
    assert numbers.reaction == (F(1, 5), F(1, 4)) and numbers.delay == (F(60, 1000), F(75, 1000))
    at_10 = light.travel[1]
    assert float(at_10.left_best) == pytest.approx(0.19231 - 0.260, abs=1e-5)     # -68 ms
    assert float(at_10.left_worst) == pytest.approx(0.19231 - 0.325, abs=1e-5)    # -133 ms
    assert float(light.travel[2].left_best) == pytest.approx(0.12462, abs=1e-5)   # +125 ms at 20 m
    # Counting the wind-up of 0.13 s:
    assert float(at_10.left_best_with_windup) == pytest.approx(0.06231, abs=1e-5)
    assert float(at_10.left_worst_with_windup) == pytest.approx(-0.00269, abs=1e-5)
    # The heavy shot's wind-up alone (0.48 s) is longer than the worst case of 0.325 s.
    assert float(heavy.travel[0].left_worst_with_windup) == pytest.approx(0.48 + 0.147059 - 0.325, abs=1e-5)
    assert all(t.left_worst_with_windup > 0 for t in heavy.travel)


def test_distance_inside_which_there_is_no_time_to_react(numbers):
    light, heavy = numbers.shots
    assert light.no_reaction_best == 1352            # 5200 x 0.260
    assert light.no_reaction_worst == 1690           # 5200 x 0.325
    assert light.no_reaction_best_with_windup == 676     # 5200 x (0.260 - 0.13)
    assert light.no_reaction_worst_with_windup == 1014   # 5200 x (0.325 - 0.13)
    assert heavy.no_reaction_best == 884             # 3400 x 0.260
    assert heavy.no_reaction_worst == 1105           # 3400 x 0.325
    assert heavy.no_reaction_best_with_windup == 0 and heavy.no_reaction_worst_with_windup == 0


def test_heavy_shot_drop(numbers):
    light, heavy = numbers.shots
    assert heavy.gravity == 245                      # 980 x 0.25
    drops = [float(t.drop) for t in heavy.travel]
    # 0.5 x 245 x (d / 3400)^2
    assert drops == pytest.approx([2.6492, 10.5969, 42.3875, 169.5502], abs=1e-3)
    assert float(heavy.drop_at_reach) == pytest.approx(264.922, abs=1e-3)     # at 50 m
    # A level shot leaves 92 + 38 = 130 cm above the ground and touches down when its centre is 22 cm up:
    # a fall of 108 cm takes sqrt(216 / 245) = 0.93895 s, 3192 cm at 3400 cm/s.
    assert heavy.level_landing == pytest.approx(3192.44, abs=0.01)
    assert light.gravity == 0 and light.level_landing is None
    assert all(t.drop == 0 for t in light.travel)


def test_reach_and_lifetime(numbers, make_project):
    light, heavy = numbers.shots
    assert light.lifetime == F(15, 13) and light.reach == 6000      # 6000 / 5200 s
    assert heavy.lifetime == F(25, 17) and heavy.reach == 5000      # 5000 / 3400 s
    slow = derived(make_project, csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "ProjectileSpeed", "400")))
    shot = slow.shots[0]
    assert (shot.lifetime, shot.reach) == (10, 4000)                # capped at 10 s
    assert [t.reachable for t in shot.travel] == [True, True, True, True]
    short = derived(make_project, csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "MaxRange", "1500")))
    assert [t.reachable for t in short.shots[0].travel] == [True, True, False, False]


def test_hit_reaction_and_time_between_hits(numbers):
    light, heavy = numbers.shots
    assert (light.hit_reaction, light.free_between_hits) == (F(14, 100), F(23, 100))   # 0.37 - 0.14
    assert (heavy.hit_reaction, heavy.free_between_hits) == (F(32, 100), F(58, 100))   # 0.90 - 0.32
    assert (light.pushback_distance, heavy.pushback_distance) == (45, 190)


def test_getting_out_of_the_way(numbers):
    light, heavy = numbers.shots
    assert light.dodge.clear == 48 and heavy.dodge.clear == 60      # 38 + radius
    assert light.dodge.strafing == F(48, 620)                       # 77 ms
    assert light.dodge.by_dash == F(48, 2600)                       # 18 ms
    # From a standstill: 620 cm/s is reached after 620 / 4200 = 0.14762 s and 45.76 cm;
    # the remaining 2.24 cm take 2.24 / 620 = 0.00361 s.
    assert light.dodge.from_standing == pytest.approx(0.15123, abs=1e-5)
    assert heavy.dodge.from_standing == pytest.approx(0.17058, abs=1e-5)


def test_time_from_standing():
    assert derive.time_from_standing(F(0), F(620), F(4200)) == 0
    assert derive.time_from_standing(F(21), F(620), F(4200)) == pytest.approx(0.1, abs=1e-9)   # sqrt(2 x 21 / 4200)
    assert derive.time_from_standing(F(100), F(620), F(0)) == math.inf


# ---- Dash ------------------------------------------------------------------------------------

def test_dash(numbers):
    dash = numbers.dashes[0]
    assert (dash.distance, dash.duration, dash.speed) == (520, F(1, 5), 2600)
    assert dash.times_walk_speed == F(2600, 620)     # 4.19 times walking speed
    assert dash.walked_in_same_time == 124           # 620 x 0.2
    assert dash.per_full_bar == 4                    # 100 / 25
    # Back to back: each dash costs 25 and 12 x 0.2 = 2.4 comes back, so 100 - 22.6 n >= 25 holds for n <= 3.
    assert (dash.sustain.uses, dash.sustain.seconds) == (4, F(4, 5))
    assert dash.sustain.wait_after == F(25, 12)      # then one dash every 2.08 s
    assert (dash.round_trip, dash.per_round_trip) == (F(3, 20), 390)
    assert (dash.limit_distance, dash.limit_speed) == (256, F(5120, 3))
    assert dash.level is True


def test_dash_duration_floor_of_the_code(make_project):
    quick = derived(make_project, csv=sample.csv_with(dash=sample.set_cell(sample.DASH_LINE, "DashDuration", "0.01")))
    assert (quick.dashes[0].duration, quick.dashes[0].speed) == (F(1, 20), 10400)   # the code uses 0.05 s


# ---- Movement --------------------------------------------------------------------------------

def test_jump(numbers):
    move = numbers.movement
    assert move.gravity == 1960                      # 980 x 2
    assert move.jump_height == F(577600, 3920)       # 760^2 / (2 x 1960)
    assert float(move.jump_height) == pytest.approx(147.347, abs=1e-3)
    assert move.time_to_top == F(760, 1960)          # 0.388 s
    assert float(move.air_time) == pytest.approx(0.77551, abs=1e-5)
    assert float(move.double_jump_height) == pytest.approx(294.694, abs=1e-3)
    assert move.highest_point == move.double_jump_height


def test_flat_jumps(numbers):
    move = numbers.movement
    assert float(move.flat_jump) == pytest.approx(480.816, abs=1e-3)                 # 620 x 0.77551
    assert move.flat_double_jump_top == pytest.approx(820.805, abs=1e-3)              # 620 x 3.41421 x 0.387755
    assert float(move.flat_double_jump_late) == pytest.approx(961.633, abs=1e-3)      # 620 x 1.55102


def test_one_jump_only(make_project):
    single = derived(make_project, character=sample.CHARACTER.replace("JumpMaxCount = 2;", "JumpMaxCount = 1;"))
    move = single.movement
    assert move.double_jump_height is None and move.flat_double_jump_late is None and move.flat_double_jump_top is None
    assert move.highest_point == move.jump_height


def test_walking(numbers):
    move = numbers.movement
    assert (move.walk_speed, move.constructor_walk_speed) == (620, 620)
    assert move.time_to_full_speed == F(620, 4200)                  # 0.148 s
    assert float(move.distance_to_full_speed) == pytest.approx(45.762, abs=1e-3)
    # Stopping: friction 9 x 2 = 18 per second, braking 3400.
    # time = ln(1 + 18 x 620 / 3400) / 18 = ln(4.28235) / 18 = 1.45450 / 18
    assert move.stop_time == pytest.approx(0.080806, abs=1e-5)
    # distance = 620 / 18 - 3400 / 324 x 1.45450 = 34.444 - 15.263
    assert move.stop_distance == pytest.approx(19.181, abs=1e-2)


def test_stopping_special_cases():
    assert derive.stopping(F(600), F(0), F(2000)) == (pytest.approx(0.3), pytest.approx(90.0))   # v / b, v^2 / 2b
    assert derive.stopping(F(600), F(0), F(0)) == (None, None)
    assert derive.stopping(F(0), F(8), F(2000)) == (0.0, 0.0)


def test_engine_defaults_are_used_when_the_code_sets_nothing(make_project):
    bare = derived(make_project, character="ASpikeCharacter::ASpikeCharacter()\n{\n}\n")
    move = bare.movement
    assert (move.jump_speed, move.gravity, move.jump_count) == (420, 980, 1)   # the engine's own values
    assert float(move.jump_height) == pytest.approx(90.0)                      # 420^2 / (2 x 980)


def test_every_formula_has_text():
    assert all(text and text[0].islower() for text in derive.FORMULAS.values())


# ---- One shot right after another ------------------------------------------------------------

def follow(numbers, first, second):
    return next(pair for pair in numbers.follow_ups if (pair.first, pair.second) == (first, second))


def test_time_to_act_between_two_hits_at_point_blank_range(numbers):
    # recovery of the first + wind-up of the second - stun of the first
    assert follow(numbers, "LightShot", "LightShot").free_at_close == F(23, 100)   # 0.24 + 0.13 - 0.14
    assert follow(numbers, "LightShot", "HeavyShot").free_at_close == F(58, 100)   # 0.24 + 0.48 - 0.14
    assert follow(numbers, "HeavyShot", "LightShot").free_at_close == F(23, 100)   # 0.42 + 0.13 - 0.32
    assert follow(numbers, "HeavyShot", "HeavyShot").free_at_close == F(58, 100)   # 0.42 + 0.48 - 0.32
    assert len(numbers.follow_ups) == 4


def test_a_faster_second_shot_catches_up_at_long_range(numbers):
    # Heavy then light. The light shot gains 1/3400 - 1/5200 = 9/88400 s on the heavy one per cm,
    # so the 0.23 s the target has at point-blank range is gone after 0.23 x 88400 / 9 = 2259 cm.
    pair = follow(numbers, "HeavyShot", "LightShot")
    assert pair.combo == (F(20332, 9), 5000)             # from 22.6 m to the heavy shot's reach
    assert float(pair.combo[0]) == pytest.approx(2259.11, abs=0.01)
    # The other three never land during the stun.
    assert follow(numbers, "LightShot", "LightShot").combo is None
    assert follow(numbers, "LightShot", "HeavyShot").combo is None
    assert follow(numbers, "HeavyShot", "HeavyShot").combo is None


def test_a_long_stun_makes_a_combo_at_every_distance(make_project):
    # A light stun of 0.4 s outlasts the 0.37 s until the next light shot.
    stunned = derived(make_project, csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "HitStunTime", "0.4")))
    assert follow(stunned, "LightShot", "LightShot").combo == (0, 6000)
    # Light then heavy: 0.24 + 0.48 - 0.4 = 0.32 s free at point-blank range, more with distance.
    assert follow(stunned, "LightShot", "HeavyShot").combo is None


def test_a_slower_second_shot_only_combos_up_close(make_project):
    # Light stun 0.8 s: light then heavy has 0.72 - 0.8 = -0.08 s at point-blank range, and the heavy
    # shot loses 9/88400 s per cm, so the combo ends after 0.08 x 88400 / 9 = 785.8 cm.
    stunned = derived(make_project, csv=sample.csv_with(light=sample.set_cell(sample.LIGHT_LINE, "HitStunTime", "0.8")))
    pair = follow(stunned, "LightShot", "HeavyShot")
    assert pair.combo[0] == 0 and float(pair.combo[1]) == pytest.approx(785.78, abs=0.01)
