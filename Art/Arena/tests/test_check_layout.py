"""Unit tests for the arena layout tools (metrics, generator, checker).

Plain Python 3 and the standard library. Run from anywhere:
    python3 -m unittest discover -s Art/Arena/tests -v

Each "broken layout" test takes the real layout, breaks one thing and expects the checker to
name that problem. The comparison with the jsonschema package runs only where it is installed.
"""

from __future__ import annotations

import copy
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ARENA_DIR = os.path.dirname(HERE)
if ARENA_DIR not in sys.path:
    sys.path.insert(0, ARENA_DIR)

import arena_layout as al  # noqa: E402
import arena_metrics as am  # noqa: E402
import check_layout as cl  # noqa: E402
import generate_layout as gl  # noqa: E402

LAYOUT = al.load_json(al.DEFAULT_LAYOUT_PATH)
SCHEMA = al.load_json(al.DEFAULT_SCHEMA_PATH)
KIT_FILE = al.load_json(al.DEFAULT_KIT_PATH)
METRICS_DATA = al.load_json(am.DEFAULT_METRICS_PATH)


def metrics(**character) -> am.Metrics:
    data = copy.deepcopy(METRICS_DATA)
    data["Character"].update(character)
    return am.Metrics(data)


def run(layout, kit_file=KIT_FILE, **character) -> cl.Report:
    return cl.check_layout(layout, SCHEMA, metrics(**character), kit_file)


def broken(change) -> dict:
    layout = copy.deepcopy(LAYOUT)
    change(layout)
    return layout


def find(layout: dict, piece: str, tag: str | None = None) -> list[int]:
    return [i for i, p in enumerate(layout["Placements"]) if p["Piece"] == piece and (tag is None or p.get("Tag") == tag)]


class MetricsTest(unittest.TestCase):
    def setUp(self):
        self.m = metrics()

    def test_jump_numbers(self):
        m = self.m
        self.assertAlmostEqual(m.gravity, 1960.0)
        self.assertAlmostEqual(m.jump_apex(), 760.0 ** 2 / (2 * 1960.0))
        self.assertAlmostEqual(m.jump_apex(), 147.35, places=2)
        self.assertAlmostEqual(m.jump_air_time(), 0.7755, places=4)
        self.assertAlmostEqual(m.max_jump_height(2), 294.69, places=2)
        self.assertAlmostEqual(m.jump_distance(0.0, 1), 480.8, places=1)
        self.assertAlmostEqual(m.jump_distance(0.0, 2), 961.6, places=1)

    def test_jump_arc_by_simulation(self):
        """The closed formulas agree with a step-by-step fall using the engine's averaging rule."""
        m = self.m
        dt, z, v, t, top = 1.0 / 240.0, 0.0, m.jump_velocity, 0.0, 0.0
        while True:
            new_v = v - m.gravity * dt
            z += 0.5 * (v + new_v) * dt
            v = new_v
            t += dt
            top = max(top, z)
            if z <= 0.0:
                break
        self.assertAlmostEqual(top, m.jump_apex(), delta=0.05)
        self.assertAlmostEqual(t, m.jump_air_time(), delta=dt)

    def test_shots_and_dash(self):
        m = self.m
        self.assertAlmostEqual(m.shot_time("LightShot", 2000.0), 2000.0 / 5200.0)
        self.assertAlmostEqual(m.shot_drop("HeavyShot", 4000.0), 0.5 * 245.0 * (4000.0 / 3400.0) ** 2)
        self.assertAlmostEqual(m.shot_drop("LightShot", 4000.0), 0.0)
        self.assertAlmostEqual(m.dash_speed, 2600.0)
        self.assertAlmostEqual(m.walk_time(4000.0), 4000.0 / 620.0 + 620.0 / 8400.0)

    def test_window_above(self):
        m = self.m
        self.assertEqual(m.window_above(300.0), 0.0)
        self.assertAlmostEqual(m.window_above(100.0, 1), 2 * math.sqrt(760.0 ** 2 - 2 * 1960.0 * 100.0) / 1960.0)
        self.assertGreater(m.window_above(260.0, 2), 0.3)
        self.assertEqual(m.window_above(160.0, 1), 0.0)

    def test_bad_metrics_are_refused(self):
        data = copy.deepcopy(METRICS_DATA)
        data["Character"]["JumpZVelocity"] = 0
        with self.assertRaises(am.MetricsError):
            am.Metrics(data)
        del data["Camera"]
        with self.assertRaises(am.MetricsError):
            am.Metrics(data)


class JumpsNeededTest(unittest.TestCase):
    def test_cases(self):
        m, rules = metrics(), cl.load_rules(metrics())
        self.assertEqual(cl.jumps_needed(m, rules, 0.0), 0)
        self.assertEqual(cl.jumps_needed(m, rules, -100.0), 0)
        self.assertEqual(cl.jumps_needed(m, rules, 100.0), 1)
        self.assertEqual(cl.jumps_needed(m, rules, 160.0), 2)
        self.assertEqual(cl.jumps_needed(m, rules, 260.0), 2)
        self.assertIsNone(cl.jumps_needed(m, rules, 290.0))
        self.assertIsNone(cl.jumps_needed(m, rules, 800.0))
        # 3 m gap, landing 1 m lower: walking off the edge is not enough, one jump is.
        self.assertEqual(cl.jumps_needed(m, rules, -100.0, 300.0), 1)
        self.assertEqual(cl.jumps_needed(m, rules, 0.0, 600.0), 2)
        self.assertIsNone(cl.jumps_needed(m, rules, 0.0, 1200.0))


class GeometryTest(unittest.TestCase):
    BOX = {"Piece": "SM_T_Box", "SizeX": 400, "SizeY": 400, "SizeZ": 260, "Shape": "Box", "Top": "Flat", "Access": "DoubleJump", "Collision": "Box"}
    RAMP = {"Piece": "SM_T_Ramp", "SizeX": 400, "SizeY": 200, "SizeZ": 100, "Shape": "Ramp", "Top": "Ramp", "Access": "Walk", "Collision": "Convex"}
    PILLAR = {"Piece": "SM_T_Pillar", "SizeX": 200, "SizeY": 200, "SizeZ": 260, "Shape": "Cylinder", "Top": "Flat", "Access": "DoubleJump", "Collision": "Convex"}

    def solid(self, piece, x=0, y=0, z=0, yaw=0):
        return cl.Solid(0, {"Piece": piece["Piece"], "X": x, "Y": y, "Z": z, "Yaw": yaw}, piece)

    def test_box_blocks_a_line_through_it(self):
        box = self.solid(self.BOX)
        self.assertTrue(box.blocks_segment((-500, 0, 130), (500, 0, 130)))
        self.assertFalse(box.blocks_segment((-500, 0, 300), (500, 0, 300)))
        self.assertFalse(box.blocks_segment((-500, 300, 130), (500, 300, 130)))
        self.assertFalse(box.blocks_segment((-500, 0, 130), (-300, 0, 130)))

    def test_line_along_the_seam_of_two_boxes_is_blocked(self):
        left, right = self.solid(self.BOX, y=-200), self.solid(self.BOX, y=200)
        line = ((-500, 0, 130), (500, 0, 130))
        self.assertTrue(cl.sight_blocked(line[0], line[1], [left, right]))

    def test_ramp_is_a_wedge(self):
        ramp = self.solid(self.RAMP)  # rises along +X: 0 at x = -200, 100 at x = +200
        self.assertFalse(ramp.blocks_segment((-150, -300, 60), (-150, 300, 60)))
        self.assertTrue(ramp.blocks_segment((150, -300, 60), (150, 300, 60)))
        turned = self.solid(self.RAMP, yaw=180)  # now high at x = -200
        self.assertTrue(turned.blocks_segment((-150, -300, 60), (-150, 300, 60)))
        self.assertAlmostEqual(ramp.surface_height_at(0, 0), 50.0)
        self.assertAlmostEqual(self.solid(self.RAMP, yaw=90).surface_height_at(0, 100), 75.0)

    def test_pillar_is_round(self):
        pillar = self.solid(self.PILLAR)
        self.assertTrue(pillar.blocks_segment((-300, 0, 100), (300, 0, 100)))
        self.assertFalse(pillar.blocks_segment((-300, 95, 100), (-95, 300, 100)))  # cuts the box corner only

    def test_shortest_walk_around_one_block(self):
        block = self.solid(self.BOX)
        length, path = cl.shortest_walk((-1000, 0), (1000, 0), [block], (-2000, -2000, 2000, 2000), 38.0)
        corner = 200 + 38 + 1
        expected = 2 * math.hypot(1000 - corner, corner) + 2 * corner
        self.assertAlmostEqual(length, expected, places=3)
        self.assertEqual(len(path), 4)

    def test_shared_edge(self):
        self.assertEqual(cl.shared_edge((0, 0, 100, 100), (100, 50, 200, 250)), 50)
        self.assertEqual(cl.shared_edge((0, 0, 100, 100), (150, 0, 250, 100)), 0)


class SchemaTest(unittest.TestCase):
    def variants(self):
        yield "valid", LAYOUT, True
        yield "missing Spawns", broken(lambda l: l.pop("Spawns")), False
        yield "wrong version", broken(lambda l: l.update(Version=2)), False
        yield "unknown field", broken(lambda l: l["Placements"][0].update(Scale=2)), False
        yield "text for a number", broken(lambda l: l["Placements"][3].update(X="12")), False
        yield "yaw of 45", broken(lambda l: l["Placements"][3].update(Yaw=45)), False
        yield "bad shape", broken(lambda l: l["Kit"][0].update(Shape="Cone")), False
        yield "bad piece name", broken(lambda l: l["Placements"][0].update(Piece="floor tile")), False
        yield "one spawn", broken(lambda l: l["Spawns"].pop()), False
        yield "zero size", broken(lambda l: l["Kit"][1].update(SizeZ=0)), False
        yield "spawn yaw 360", broken(lambda l: l["Spawns"][0].update(Yaw=360)), False
        yield "not an object", [1, 2, 3], False

    def test_built_in_validator(self):
        for name, layout, valid in self.variants():
            with self.subTest(name):
                self.assertEqual(cl.validate_schema(layout, SCHEMA) == [], valid)

    def test_agrees_with_jsonschema_package(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("the jsonschema package is not installed")
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        validator = jsonschema.Draft202012Validator(SCHEMA)
        for name, layout, valid in self.variants():
            with self.subTest(name):
                self.assertEqual(validator.is_valid(layout), valid)

    def test_schema_error_stops_the_run(self):
        report = run(broken(lambda l: l.pop("Kit")))
        self.assertEqual(report.codes("ERROR"), {"schema"})


class GeneratorTest(unittest.TestCase):
    def test_full_file_is_current(self):
        half = al.load_json(gl.DEFAULT_HALF_PATH)
        layout = gl.build_layout(half, KIT_FILE, os.path.basename(gl.DEFAULT_HALF_PATH))
        with open(al.DEFAULT_LAYOUT_PATH, "r", encoding="utf-8") as handle:
            self.assertEqual(al.dump_layout(layout), handle.read())

    def test_markers_swap_sides(self):
        a = [p for p in LAYOUT["Placements"] if p["Piece"] == "SM_Arena_MarkerA"]
        b = [p for p in LAYOUT["Placements"] if p["Piece"] == "SM_Arena_MarkerB"]
        self.assertEqual(len(a), len(b))
        self.assertTrue(all(p["X"] < 0 for p in a) and all(p["X"] > 0 for p in b))

    def test_kit_is_small(self):
        self.assertTrue(8 <= len(LAYOUT["Kit"]) <= 12)


class RealLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = run(LAYOUT)

    def test_no_errors(self):
        self.assertEqual(self.report.errors, [])

    def test_facts(self):
        facts = self.report.facts
        self.assertEqual(facts["SpawnDistance"], 4000.0)
        self.assertEqual(facts["SpawnSightLinesOpen"], 0)
        self.assertTrue(6.0 <= facts["WalkTime"] <= 9.0)
        self.assertGreater(facts["WalkPathLength"], facts["SpawnDistance"])
        self.assertEqual(facts["ReachableHeights"], [100.0, 260.0])
        self.assertEqual(facts["DeadEndCells"], 0)
        self.assertEqual(facts["SpotsFullyHidden"], 0)

    def test_every_surface_is_reached_as_declared(self):
        wanted = {"SingleJump": (0, 1), "DoubleJump": (2,)}
        for surface in self.report.facts["Surfaces"]:
            with self.subTest(surface["Name"]):
                self.assertIn(surface["Jumps"], wanted[surface["Access"]])

    def test_holds_without_the_kit_file(self):
        self.assertEqual(run(LAYOUT, kit_file=None).errors, [])


class BrokenLayoutTest(unittest.TestCase):
    def expect(self, layout, code, kit_file=KIT_FILE, **character):
        report = run(layout, kit_file, **character)
        self.assertIn(code, report.codes("ERROR"), report.text())
        return report

    def test_piece_off_the_grid(self):
        self.expect(broken(lambda l: l["Placements"][find(l, "SM_Arena_Pillar")[0]].update(X=-1430)), "grid-xy")

    def test_piece_off_the_height_grid(self):
        self.expect(broken(lambda l: l["Placements"][find(l, "SM_Arena_Pillar")[0]].update(Z=10)), "grid-z")

    def test_missing_partner(self):
        self.expect(broken(lambda l: l["Placements"].pop(find(l, "SM_Arena_Pillar")[1])), "symmetry-piece")

    def test_marker_not_swapped(self):
        self.expect(broken(lambda l: l["Placements"][find(l, "SM_Arena_MarkerB")[0]].update(Piece="SM_Arena_MarkerA")), "symmetry-piece")

    def test_spawn_moved(self):
        report = self.expect(broken(lambda l: l["Spawns"][1].update(Y=300)), "symmetry-spawn")
        self.assertIn("spawn-facing", report.codes("ERROR"))

    def test_spawn_turned(self):
        self.expect(broken(lambda l: l["Spawns"][1].update(Yaw=90)), "spawn-facing")

    def test_spawn_off_the_grid(self):
        self.expect(broken(lambda l: l["Spawns"][0].update(X=-2010)), "grid-spawn")

    def test_piece_on_a_spawn(self):
        def change(l):
            l["Placements"].append({"Piece": "SM_Arena_Pillar", "X": -2000, "Y": 100, "Z": 0, "Yaw": 0, "Tag": "Test"})
        self.expect(broken(change), "spawn-blocked")

    def test_spawn_in_the_air(self):
        self.expect(broken(lambda l: [s.update(Z=100) for s in l["Spawns"]]), "spawn-off-floor")

    def test_same_piece_twice(self):
        self.expect(broken(lambda l: l["Placements"].append(dict(l["Placements"][find(l, "SM_Arena_Pillar")[0]]))), "overlap")

    def test_no_cover_between_the_spawns(self):
        def change(l):
            l["Placements"] = [p for p in l["Placements"] if p.get("Tag") not in ("Centre", "A.Screen", "B.Screen")]
        self.expect(broken(change), "cover-spawn-line")

    def test_gap_in_the_boundary(self):
        for index in range(0, 40, 3):
            with self.subTest(index):
                self.expect(broken(lambda l: l["Placements"].pop(find(l, "SM_Arena_WallBoundary")[index])), "boundary-gap")

    def test_gap_in_the_boundary_behind_a_spawn_lets_a_player_walk_out(self):
        def change(l):
            l["Placements"] = [p for p in l["Placements"] if not (p["Piece"] == "SM_Arena_WallBoundary" and abs(p["Y"]) < 1 and p["X"] < 0)]
        self.expect(broken(change), "boundary-leak")

    def test_hole_in_the_floor(self):
        self.expect(broken(lambda l: l["Placements"].pop(find(l, "SM_Arena_Floor")[10])), "boundary-floor")

    def test_boundary_too_low(self):
        def change(l):
            al.kit_by_name(l["Kit"])["SM_Arena_WallBoundary"]["SizeZ"] = 600
        self.expect(broken(change), "boundary-low", kit_file=None)

    def test_unknown_piece(self):
        report = run(broken(lambda l: l["Placements"][5].update(Piece="SM_Arena_Nothing")))
        self.assertEqual(report.codes("ERROR"), {"kit-unknown-piece"})

    def test_kit_table_out_of_date(self):
        def change(l):
            al.kit_by_name(l["Kit"])["SM_Arena_WallHalf"]["SizeZ"] = 120
        self.expect(broken(change), "kit-stale")

    def test_steps_turned_away_from_the_terrace(self):
        self.expect(broken(lambda l: l["Placements"][find(l, "SM_Arena_Steps")[0]].update(Yaw=270)), "reach-ramp-top")

    def test_ramp_too_steep(self):
        def change(l):
            al.kit_by_name(l["Kit"])["SM_Arena_Ramp"]["SizeX"] = 100
            for p in l["Placements"]:
                if p["Piece"] == "SM_Arena_Ramp":
                    p["X"] += 150 if p["X"] < 0 else -150
        self.expect(broken(change), "reach-slope", kit_file=None)

    def test_something_standing_on_a_platform(self):
        def change(l):
            l["Placements"].append({"Piece": "SM_Arena_WallHalf", "X": -1000, "Y": 1200, "Z": 160, "Yaw": 0, "Tag": "Test"})
        self.expect(broken(change), "reach-headroom")

    def test_stronger_jump_breaks_double_jump_only(self):
        """With 800 cm/s a single jump rises 163 cm, more than the 160 cm from a low piece to a high one."""
        self.expect(LAYOUT, "reach-double-margin", JumpZVelocity=800.0)

    def test_much_stronger_jump_reaches_the_top_in_one(self):
        self.expect(LAYOUT, "reach-double", JumpZVelocity=1100.0)

    def test_weaker_jump_cannot_reach(self):
        report = self.expect(LAYOUT, "reach-double", JumpZVelocity=600.0)
        self.assertIn("reach-single", report.codes("ERROR"))

    def test_single_jump_only_character(self):
        self.expect(LAYOUT, "reach-double", JumpMaxCount=1)

    def test_slow_walker(self):
        self.expect(LAYOUT, "route-time", WalkSpeed=400.0)

    def test_fast_walker(self):
        self.expect(LAYOUT, "route-time", WalkSpeed=900.0)

    def test_walled_in_spawn_has_no_route(self):
        def change(l):
            for y in (-1200, -800, -400, 0, 400, 800, 1200):
                l["Placements"].append({"Piece": "SM_Arena_BlockTall", "X": -1000, "Y": y, "Z": 0, "Yaw": 0, "Tag": "Test"})
            l["Placements"] = [p for p in l["Placements"] if not (p["Piece"] != "SM_Arena_BlockTall" and p["Piece"] != "SM_Arena_Floor"
                                                                    and -1200 < p["X"] < -800 and p["Z"] < 800)]
        self.expect(broken(change), "route-none")

    def test_alcove_is_a_dead_end(self):
        def change(l):
            # Three tall blocks around the floor square at (800, -200): open only towards -Y.
            for x, y in ((400, 0), (800, 200), (1200, 0), (400, -400), (1200, -400)):
                l["Placements"].append({"Piece": "SM_Arena_BlockTall", "X": x, "Y": y, "Z": 0, "Yaw": 0, "Tag": "Test"})
            l["Placements"] = [p for p in l["Placements"] if p.get("Tag") != "B.Screen"]
        self.expect(broken(change), "dead-end")

    def test_one_way_wall_near_a_spawn(self):
        """A wall taller than the muzzle but lower than the head, close to a spawn: others can hit
        the head of the player standing there, who cannot shoot back over it."""
        def change(l):
            l["Kit"].append({"Piece": "SM_Test_Wall150", "SizeX": 100, "SizeY": 400, "SizeZ": 150, "Shape": "Box", "Top": "Flat",
                             "Access": "DoubleJump", "Collision": "Box", "YawSymmetry": 180, "Partner": "SM_Test_Wall150", "Material": "M_Test"})
            l["Placements"].append({"Piece": "SM_Test_Wall150", "X": -1700, "Y": 0, "Z": 0, "Yaw": 0, "Tag": "Test"})
        self.expect(broken(change), "exposure-hidden", kit_file=None)


class CommandLineTest(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(cl.main([]), 0)
        self.assertEqual(cl.main(["--layout", os.path.join(ARENA_DIR, "no_such_file.json")]), 2)
        self.assertEqual(gl.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
