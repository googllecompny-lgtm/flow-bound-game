"""Unit tests of the pre-export validator.

Each test builds a small rig that passes every check, breaks exactly one
rule, and expects the validator to name that rule.
"""

import math
import unittest

import bpy

import rig_factory as rf
from charpipe import validation
from charpipe.validation import ERROR, WARNING


def check(rig, **options):
    return validation.validate(rig.scene, rig.arm, validation.Options(**options))


class ValidatorTests(unittest.TestCase):

    def assertReports(self, report, code, severity=ERROR):
        self.assertIn(code, report.codes(severity),
                      "expected %s [%s]; got:\n%s" % (severity, code, report.format()))

    def assertClean(self, report):
        self.assertEqual([], report.issues, report.format())

    # ---- a rig that breaks nothing -------------------------------------------
    def test_good_rig_has_no_problems(self):
        self.assertClean(check(rf.good_rig()))

    def test_good_rig_in_centimetres_has_no_problems(self):
        self.assertClean(check(rf.good_rig(unit_scale=0.01)))

    def test_good_rig_at_60_fps_when_the_project_is_60(self):
        self.assertClean(check(rf.good_rig(fps=60), fps=60))

    def test_validator_changes_nothing(self):
        rig = rf.good_rig()
        rf.new_action(rig.arm, "A_Test_Other")                 # a second action, so the check has to switch
        rf.key_rotation(rig.arm, "hand_l", 0)
        rf.key_rotation(rig.arm, "hand_l", 12, (1, 0, 0), 20.0)
        rig.scene.frame_set(7)
        rig.arm.pose.bones["pelvis"].location = (0.0, 0.0, 0.25)   # a pose value that no action keys

        def state():
            return (rig.arm.animation_data.action.name, rig.scene.frame_current,
                    [tuple(round(v, 6) for v in b.rotation_quaternion) for b in rig.arm.pose.bones],
                    [tuple(round(v, 6) for v in b.location) for b in rig.arm.pose.bones])

        before = state()
        self.assertEqual([], check(rig).errors)
        self.assertEqual(before, state())

    def test_every_code_has_a_rule_text(self):
        for code, text in validation.CODES.items():
            self.assertTrue(text.endswith("."), code)

    # ---- armature object -----------------------------------------------------
    def test_wrong_armature_name_is_a_warning(self):
        report = check(rf.good_rig(armature_name="Hero_Rig"))
        self.assertReports(report, "armature-name", WARNING)
        self.assertEqual([], report.errors, report.format())

    def test_wrong_armature_name_is_an_error_when_strict(self):
        self.assertReports(check(rf.good_rig(armature_name="Hero_Rig"), strict_names=True), "armature-name")

    def test_armature_scale_not_applied(self):
        rig = rf.good_rig()
        rig.arm.scale = (100, 100, 100)
        bpy.context.view_layer.update()
        report = check(rig)
        self.assertReports(report, "armature-transform")
        self.assertIn("scale is (100, 100, 100)", report.format())

    def test_armature_rotation_not_applied(self):
        rig = rf.good_rig()
        rig.arm.rotation_euler = (math.radians(90), 0, 0)
        bpy.context.view_layer.update()
        report = check(rig)
        self.assertReports(report, "armature-transform")
        self.assertIn("rotation is 90 degrees", report.format())

    def test_armature_location_not_applied(self):
        rig = rf.good_rig()
        rig.arm.location = (0, 0, 0.5)
        bpy.context.view_layer.update()
        self.assertReports(check(rig), "armature-transform")

    def test_armature_moved_by_a_parent(self):
        rig = rf.good_rig()
        empty = bpy.data.objects.new("Mover", None)
        rig.scene.collection.objects.link(empty)
        empty.location = (1, 0, 0)
        rig.arm.parent = empty
        bpy.context.view_layer.update()
        self.assertReports(check(rig), "armature-parent")

    def test_armature_left_in_rest_position(self):
        rig = rf.good_rig()
        rig.arm.data.pose_position = 'REST'
        self.assertReports(check(rig), "armature-rest-position")

    # ---- meshes ---------------------------------------------------------------
    def test_mesh_scale_not_applied(self):
        rig = rf.good_rig()
        rig.mesh.scale = (2, 2, 2)
        bpy.context.view_layer.update()
        self.assertReports(check(rig), "mesh-transform")

    def test_no_mesh_is_a_warning(self):
        rig = rf.good_rig()
        bpy.data.objects.remove(rig.mesh)
        self.assertReports(check(rig), "mesh-missing", WARNING)

    def test_two_armature_modifiers(self):
        rig = rf.good_rig()
        extra = rig.mesh.modifiers.new("Armature2", 'ARMATURE')
        extra.object = rig.arm
        self.assertReports(check(rig), "mesh-modifier")

    def test_shape_keys_are_a_warning(self):
        rig = rf.good_rig()
        rig.mesh.shape_key_add(name="Basis")
        rig.mesh.shape_key_add(name="Smile")
        self.assertReports(check(rig), "mesh-shape-keys", WARNING)

    # ---- root bone and hierarchy ------------------------------------------------
    def test_missing_root_bone(self):
        rig = rf.good_rig()
        rig.arm.data.bones["root"].name = "base"
        self.assertReports(check(rig), "root-missing")

    def test_root_without_deform_flag(self):
        rig = rf.good_rig()
        rig.arm.data.bones["root"].use_deform = False
        self.assertReports(check(rig), "root-not-deform")

    def test_root_not_at_origin(self):
        rig = rf.good_rig()
        bones = rf.edit_bones(rig.arm)
        bones["root"].head = (0, 0, 0.1)
        bones["root"].tail = (0, 0.25, 0.1)
        rf.done_editing()
        self.assertReports(check(rig), "root-not-at-origin")

    def test_root_with_a_parent(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "master", None, (0, 0, 0), (0, 0.5, 0), deform=False)
        bones = rf.edit_bones(rig.arm)
        bones["root"].parent = bones["master"]
        rf.done_editing()
        self.assertReports(check(rig), "root-has-parent")

    def test_root_pointing_up_is_a_warning(self):
        rig = rf.good_rig()
        bones = rf.edit_bones(rig.arm)
        bones["root"].tail = (0, 0, 0.25)
        rf.done_editing()
        report = check(rig)
        self.assertReports(report, "root-rotated", WARNING)
        self.assertEqual([], report.errors, report.format())

    def test_second_top_level_bone(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "prop", None, (0.5, 0, 0), (0.5, 0, 0.3))
        self.assertReports(check(rig), "bone-outside-root")

    def test_mechanism_bone_inside_the_deform_chain(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "MCH-arm", "spine_01", (0.2, 0, 1.4), (0.2, 0, 1.5), deform=False)
        bones = rf.edit_bones(rig.arm)
        bones["upperarm_l"].parent = bones["MCH-arm"]
        rf.done_editing()
        report = check(rig)
        self.assertReports(report, "bone-broken-chain")
        self.assertIn("Rigify", report.format())

    def test_bone_names_that_differ_only_in_case(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "Hand_L", "lowerarm_l", (0.8, 0, 1.4), (0.9, 0, 1.5))
        self.assertReports(check(rig), "bone-name-clash")

    def test_bone_name_with_a_dot_is_a_warning(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "thumb.L", "hand_l", (0.9, 0, 1.4), (0.95, -0.05, 1.4))
        self.assertReports(check(rig), "bone-name-characters", WARNING)

    def test_stretch_constraint_is_reported(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "ctrl_target", "root", (1.2, 0, 1.4), (1.2, 0, 1.5), deform=False)
        constraint = rig.arm.pose.bones["lowerarm_l"].constraints.new('STRETCH_TO')
        constraint.target = rig.arm
        constraint.subtarget = "ctrl_target"
        bpy.context.view_layer.update()
        report = check(rig)
        self.assertReports(report, "bone-stretch", WARNING)
        self.assertReports(report, "bone-scale-animated")

    def test_a_real_rigify_rig_is_refused(self):
        """Rigify's own rig is an animation rig: its limb deform bones hang off mechanism bones."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            bpy.ops.preferences.addon_enable(module="rigify")
            bpy.ops.object.armature_human_metarig_add()
            metarig = bpy.context.object
            bpy.ops.pose.rigify_generate()
        except Exception as error:      # Rigify missing or changed: not this tool's fault
            self.skipTest("Rigify could not generate a rig here: %s" % error)
        generated = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o is not metarig][0]
        scene = bpy.context.scene
        scene.render.fps = 30
        report = validation.validate(scene, generated, validation.Options(check_meshes=False, check_actions=False))
        self.assertReports(report, "bone-broken-chain")
        self.assertReports(report, "bone-outside-root")
        self.assertReports(report, "root-not-deform")
        self.assertIn("Rigify", report.format())

    # ---- scene ----------------------------------------------------------------
    def test_frame_rate_24(self):
        report = check(rf.good_rig(fps=24))
        self.assertReports(report, "frame-rate")
        self.assertIn("Blender's default is 24", report.format())

    def test_fractional_frame_rate(self):
        rig = rf.good_rig()
        rig.scene.render.fps_base = 1.001
        self.assertReports(check(rig), "frame-rate")

    def test_unusual_unit_scale(self):
        rig = rf.good_rig()
        rig.scene.unit_settings.scale_length = 0.5
        self.assertReports(check(rig), "units")

    def test_metre_sized_character_in_a_centimetre_scene(self):
        rig = rf.good_rig()
        rig.scene.unit_settings.scale_length = 0.01
        report = check(rig)
        self.assertReports(report, "height")
        self.assertIn("1.8 cm tall", report.format())

    # ---- weights ----------------------------------------------------------------
    def test_weights_on_a_bone_without_the_deform_flag(self):
        rig = rf.good_rig()
        rf.add_bone(rig.arm, "ctrl_chest", "spine_01", (0, 0, 1.3), (0, -0.2, 1.3), deform=False)
        group = rig.mesh.vertex_groups.new(name="ctrl_chest")
        group.add([8, 9], 0.5, 'REPLACE')
        report = check(rig)
        self.assertReports(report, "weights-non-deform")
        self.assertIn("'ctrl_chest' (2 vertices)", report.format())

    def test_vertices_without_weights(self):
        rig = rf.good_rig()
        rig.mesh.vertex_groups["spine_01"].remove([8, 9, 10])
        report = check(rig)
        self.assertReports(report, "weights-missing")
        self.assertIn("3 of 12 vertices", report.format())

    def test_too_many_influences(self):
        rig = rf.good_rig()
        names = []
        for index in range(9):
            name = "extra_%02d" % index
            rf.add_bone(rig.arm, name, "spine_01", (0, 0, 1.3), (0, 0.1 + 0.01 * index, 1.3))
            names.append(name)
        rig.mesh.vertex_groups["spine_01"].remove([8])
        for name in names:
            rig.mesh.vertex_groups.new(name=name).add([8], 1.0 / 9.0, 'REPLACE')
        report = check(rig)
        self.assertReports(report, "weights-too-many")
        self.assertIn("more than 8 bones (the most is 9)", report.format())
        # The same vertex passes when the limit is raised, and is then only a warning.
        report = check(rig, max_influences=12)
        self.assertNotIn("weights-too-many", report.codes(ERROR))
        self.assertReports(report, "weights-too-many", WARNING)

    def test_weights_that_do_not_add_up(self):
        rig = rf.good_rig()
        rig.mesh.vertex_groups["spine_01"].add([8, 9], 0.4, 'REPLACE')
        self.assertReports(check(rig), "weights-not-normalised", WARNING)

    def test_vertex_group_without_a_bone_is_a_warning(self):
        rig = rf.good_rig()
        rig.mesh.vertex_groups.new(name="old_bone").add([0], 0.2, 'REPLACE')
        self.assertReports(check(rig), "weights-unknown-group", WARNING)

    # ---- actions ----------------------------------------------------------------
    def test_scale_keys_that_change_a_bone(self):
        rig = rf.good_rig()
        bone = rig.arm.pose.bones["lowerarm_l"]
        bone.scale = (1, 1, 1)
        bone.keyframe_insert("scale", frame=0)
        bone.scale = (1.3, 1.3, 1.3)
        bone.keyframe_insert("scale", frame=20)
        rf.reset_pose(rig.arm)
        report = check(rig)
        self.assertReports(report, "bone-scale-keys")
        self.assertReports(report, "bone-scale-animated")

    def test_scale_keys_that_are_all_one_are_a_warning(self):
        rig = rf.good_rig()
        bone = rig.arm.pose.bones["lowerarm_l"]
        bone.keyframe_insert("scale", frame=0)
        bone.keyframe_insert("scale", frame=20)
        report = check(rig)
        self.assertReports(report, "bone-scale-keys", WARNING)
        self.assertEqual([], report.errors, report.format())

    def test_action_with_all_keys_on_one_frame(self):
        rig = rf.good_rig()
        rf.new_action(rig.arm, "A_Test_Pose")
        rf.key_rotation(rig.arm, "upperarm_l", 5, (1, 0, 0), 30.0)
        report = check(rig)
        self.assertReports(report, "action-no-frames")
        self.assertIn("A_Test_Pose", report.format())

    def test_action_that_is_empty_or_missing(self):
        rig = rf.good_rig()
        bpy.data.actions.new("A_Empty")
        report = check(rig, action_names=["A_Empty", "A_DoesNotExist"])
        self.assertReports(report, "action-not-found")
        self.assertIn("A_Empty", report.format())
        self.assertIn("A_DoesNotExist", report.format())

    def test_action_that_ends_between_frames(self):
        rig = rf.good_rig()
        rf.new_action(rig.arm, "A_Test_Half")
        rf.key_rotation(rig.arm, "upperarm_l", 0)
        rf.key_rotation(rig.arm, "upperarm_l", 10.5, (1, 0, 0), 30.0)
        self.assertReports(check(rig), "action-fractional-range")

    def test_travel_keyed_on_the_armature_object(self):
        rig = rf.good_rig()
        rig.arm.location = (0, 0, 0)
        rig.arm.keyframe_insert("location", frame=0)
        rig.arm.location = (0, -3, 0)
        rig.arm.keyframe_insert("location", frame=20)
        rig.scene.frame_set(0)
        self.assertReports(check(rig), "action-object-motion")

    def test_keys_for_a_bone_that_no_longer_exists(self):
        rig = rf.good_rig()
        rig.arm.data.bones["hand_l"].name = "palm_l"     # Blender renames the F-curves too, so undo that
        for bag in validation.find_action_channelbag(rig.action, rig.arm).fcurves:
            if "palm_l" in bag.data_path:
                bag.data_path = bag.data_path.replace("palm_l", "hand_l")
        self.assertReports(check(rig), "action-unknown-bones", WARNING)

    def test_two_actions_with_the_same_file_name(self):
        rig = rf.good_rig()
        rf.new_action(rig.arm, "Test_Step")
        rf.key_rotation(rig.arm, "upperarm_l", 0)
        rf.key_rotation(rig.arm, "upperarm_l", 10, (1, 0, 0), 30.0)
        self.assertReports(check(rig), "action-file-clash")

    def test_no_action_is_a_warning(self):
        rig = rf.good_rig()
        rig.arm.animation_data_clear()
        bpy.data.actions.remove(rig.action)
        self.assertReports(check(rig), "action-none", WARNING)


if __name__ == "__main__":
    unittest.main(argv=["test_validation"])
