"""Tests of the export tool and of the round-trip check, on rigs that are not the mannequin.

They cover what the mannequin cannot: a rig with control bones and
constraints under another object name, a clip that does not start at frame
0, a scene built in centimetres, and a deliberately wrong export that the
round-trip check has to catch.
"""

import json
import os
import tempfile
import unittest

import bpy

import rig_factory as rf
from charpipe import export, roundtrip, rules, validation
from charpipe.fbx_reader import FbxScene


def failed(rows):
    return [row.check for row in rows if not row.passed]


def table(rows):
    return roundtrip.format_table(rows)


def hand_made_rig():
    """A rig as an animator might leave it: its own object names, a control bone, a constraint."""
    rig = rf.good_rig(armature_name="Hero_Rig", mesh_name="Hero", first_frame=10)
    rf.add_bone(rig.arm, "ctrl_arm", "root", (0.5, 0.3, 1.4), (0.5, 0.3, 1.6), deform=False)
    constraint = rig.arm.pose.bones["lowerarm_l"].constraints.new('COPY_ROTATION')
    constraint.target = rig.arm
    constraint.subtarget = "ctrl_arm"
    # A second action that keys the control bone only: the forearm moves through the constraint alone.
    rf.new_action(rig.arm, "Hero_Wave")
    rf.key_rotation(rig.arm, "ctrl_arm", 10)
    rf.key_rotation(rig.arm, "ctrl_arm", 25, (1, 0, 0), 70.0)
    rf.key_rotation(rig.arm, "ctrl_arm", 40)
    rf.reset_pose(rig.arm)
    rig.scene.frame_set(10)
    return rig


class ExportTests(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="charpipe_test_")
        self.out = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def export(self, rig, **kwargs):
        return export.export_character(rig.scene, rig.arm, self.out, log=lambda _line: None, **kwargs)

    def test_hand_made_rig_exports_and_round_trips(self):
        rig = hand_made_rig()
        report = validation.validate(rig.scene, rig.arm)
        self.assertEqual([], report.errors, report.format())
        self.assertIn("armature-name", report.codes(validation.WARNING))

        manifest = self.export(rig)
        self.assertEqual(sorted(os.listdir(self.out)),
                         ["A_Hero_Wave.fbx", "A_Test_Step.fbx", "SK_Hero.fbx", rules.MANIFEST_NAME])
        self.assertEqual(6, manifest["deform_bone_count"])
        self.assertNotIn("ctrl_arm", [bone["name"] for bone in manifest["bones"]])
        wave = [entry for entry in manifest["animations"] if entry["action"] == "Hero_Wave"][0]
        self.assertEqual((10, 40, 31), (wave["frame_start"], wave["frame_end"], wave["frame_count"]))
        self.assertEqual((0, 30), (wave["file_frame_start"], wave["file_frame_end"]))
        # The constraint was baked: the hand moved although no deform bone has a key in this action.
        first, middle = wave["sample_heads_cm"]["10"]["hand_l"], wave["sample_heads_cm"]["25"]["hand_l"]
        moved = sum((a - b) ** 2 for a, b in zip(first, middle)) ** 0.5
        self.assertGreater(moved, 20.0)

        # The source file is as it was.
        self.assertEqual("Hero_Rig", rig.arm.name)
        self.assertEqual("Hero", rig.mesh.name)
        self.assertIsNone(bpy.data.objects.get(rules.ARMATURE_NAME))
        self.assertEqual(1, len(bpy.data.scenes))
        self.assertEqual("Hero_Wave", rig.arm.animation_data.action.name)
        self.assertEqual(10, rig.scene.frame_current)

        fbx = FbxScene.load(os.path.join(self.out, "SK_Hero.fbx"))
        self.assertEqual(["Armature"], [m.name for m in fbx.top_level_models() if m.subtype == "Null"])
        self.assertNotIn("ctrl_arm", [bone.name for bone in fbx.bones()])

        rows = roundtrip.run(self.out)
        self.assertEqual([], failed(rows), table(rows))

    def test_source_named_armature_keeps_its_names(self):
        rig = rf.good_rig()
        self.export(rig)
        self.assertEqual("Armature", rig.arm.name)
        self.assertEqual("SK_Test", rig.mesh.name)
        self.assertEqual("SK_Test", rig.mesh.data.name)
        self.assertEqual(2, len(bpy.data.objects))
        self.assertEqual(["A_Test_Step"], [action.name for action in bpy.data.actions])

    def test_metre_scene_is_rescaled_to_centimetres(self):
        manifest = self.export(rf.good_rig())
        self.assertEqual(100.0, manifest["units"]["rescale_factor"])
        self.assertAlmostEqual(180.0, manifest["mesh"]["height_cm"], places=3)
        self.assertAlmostEqual(200.0, manifest["animations"][0]["root_travel_cm"], places=3)
        rows = roundtrip.run(self.out)
        self.assertEqual([], failed(rows), table(rows))

    def test_centimetre_scene_is_exported_as_it_is(self):
        manifest = self.export(rf.good_rig(unit_scale=0.01))
        self.assertEqual(1.0, manifest["units"]["rescale_factor"])
        self.assertAlmostEqual(180.0, manifest["mesh"]["height_cm"], places=3)
        self.assertAlmostEqual(200.0, manifest["animations"][0]["root_travel_cm"], places=3)
        rows = roundtrip.run(self.out)
        self.assertEqual([], failed(rows), table(rows))

    def test_two_exports_measure_the_same(self):
        first = self.export(rf.good_rig())
        second = self.export(rf.good_rig())
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_one_action_only_and_no_mesh(self):
        rig = hand_made_rig()
        manifest = self.export(rig, action_names=["Hero_Wave"], write_mesh=False)
        self.assertIsNone(manifest["mesh"])
        self.assertEqual(sorted(os.listdir(self.out)), ["A_Hero_Wave.fbx", rules.MANIFEST_NAME])

    def test_unknown_action_name_is_refused(self):
        rig = rf.good_rig()
        with self.assertRaises(export.ExportError):
            self.export(rig, action_names=["A_NoSuchAction"])

    def test_forced_export_of_an_unapplied_scale_writes_what_the_viewport_shows(self):
        rig = rf.good_rig()
        rig.arm.scale = (2, 2, 2)
        bpy.context.view_layer.update()
        self.assertIn("armature-transform", validation.validate(rig.scene, rig.arm).codes(validation.ERROR))
        manifest = self.export(rig)
        self.assertAlmostEqual(360.0, manifest["mesh"]["height_cm"], places=3)
        self.assertAlmostEqual(400.0, manifest["animations"][0]["root_travel_cm"], places=3)
        rows = roundtrip.run(self.out)
        self.assertEqual([], failed(rows), table(rows))


class RoundTripCatchesMistakesTests(unittest.TestCase):
    """The check is only worth something if it fails on a wrong file."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="charpipe_test_")
        self.out = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_blender_default_export_fails_the_check(self):
        rig = rf.good_rig()
        manifest = export.export_character(rig.scene, rig.arm, self.out, log=lambda _line: None)
        # Overwrite the mesh file with what File > Export > FBX writes when nothing is changed.
        path = os.path.join(self.out, manifest["mesh"]["file"])
        bpy.ops.export_scene.fbx(filepath=path, check_existing=False)
        rows = roundtrip.check_file(path, manifest, manifest["mesh"], True)
        names = failed(rows)
        self.assertIn("Bone count = deform bones in Blender", names, table(rows))                 # leaf bones
        self.assertIn("Bone names (no leaf bones, none missing)", names, table(rows))
        self.assertIn("Scale of every node (Armature, mesh, all bones)", names, table(rows))      # scale 100
        self.assertIn("Animation in the mesh file", names, table(rows))

    def test_wrong_distance_fails_the_check(self):
        rig = rf.good_rig()
        export.export_character(rig.scene, rig.arm, self.out, log=lambda _line: None)
        manifest_path = os.path.join(self.out, rules.MANIFEST_NAME)
        with open(manifest_path, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["animations"][0]["root_travel_cm"] = 300.0          # the file really holds 200
        manifest["animations"][0]["frame_end"] += 1                  # and one frame fewer than claimed
        manifest["animations"][0]["frame_count"] += 1
        with open(manifest_path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle)
        rows = roundtrip.run(self.out)
        names = failed(rows)
        self.assertIn("Root bone travel in file units", names, table(rows))
        self.assertIn("Re-import: root bone travel", names, table(rows))
        self.assertIn("Keys on the root bone (one per frame, no key removed)", names, table(rows))
        self.assertIn("Re-import: frame range (the file starts its clock at 0)", names, table(rows))


if __name__ == "__main__":
    unittest.main(argv=["test_export_roundtrip"])
