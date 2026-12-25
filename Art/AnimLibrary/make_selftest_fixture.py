"""Build a small synthetic animated character to test the survey scripts.

What it makes: a block figure 1.80 m tall on a 23-bone skeleton with seven
short animation clips, written as one GLB file, two FBX files (two different
scale settings) and a zip archive of them. Everything is generated here from
numbers in this file. It is NOT library art and is not for the game: it only
exists so that inventory_library.py and render_contact_sheet.py can be run
and checked when no library file is on the machine.

How to run (either form):
    blender --background --python make_selftest_fixture.py -- --out-dir <folder>
    <python with bpy> make_selftest_fixture.py -- --out-dir <folder>
Without --out-dir the files go to the system temporary folder, never into
the repository.

Known truths that selftest.py checks against are returned by `truth()`.
"""

import argparse
import math
import os
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animlib_common as common  # noqa: E402

FPS = 30
HEIGHT_M = 1.80
PACK_NAME = "SelfTest_Pack"

# Bone name: (head, tail, parent). Metres, Blender axes, character faces -Y,
# its left side is +X, feet on Z = 0.
_SIDE = {
    "clavicle": ((0.03, 0.0, 1.45), (0.18, 0.0, 1.45), "spine_03"),
    "upperarm": ((0.18, 0.0, 1.45), (0.46, 0.0, 1.45), "clavicle"),
    "lowerarm": ((0.46, 0.0, 1.45), (0.72, 0.0, 1.45), "upperarm"),
    "hand": ((0.72, 0.0, 1.45), (0.88, 0.0, 1.45), "lowerarm"),
    "thigh": ((0.10, 0.0, 0.95), (0.10, 0.0, 0.50), "pelvis"),
    "calf": ((0.10, 0.0, 0.50), (0.10, 0.0, 0.08), "thigh"),
    "foot": ((0.10, 0.0, 0.08), (0.10, -0.14, 0.02), "calf"),
    "ball": ((0.10, -0.14, 0.02), (0.10, -0.24, 0.02), "foot"),
}
_CENTRE = [
    ("root", (0.0, 0.0, 0.0), (0.0, 0.25, 0.0), None),
    ("pelvis", (0.0, 0.0, 0.95), (0.0, 0.0, 1.05), "root"),
    ("spine_01", (0.0, 0.0, 1.05), (0.0, 0.0, 1.20), "pelvis"),
    ("spine_02", (0.0, 0.0, 1.20), (0.0, 0.0, 1.35), "spine_01"),
    ("spine_03", (0.0, 0.0, 1.35), (0.0, 0.0, 1.50), "spine_02"),
    ("neck_01", (0.0, 0.0, 1.50), (0.0, 0.0, 1.60), "spine_03"),
    ("head", (0.0, 0.0, 1.60), (0.0, 0.0, 1.80), "neck_01"),
]
_SIDE_ORDER = ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")

# Box: (bone, centre, half size). One box is 6 quads = 12 triangles.
_CENTRE_BOXES = [
    ("pelvis", (0.0, 0.0, 0.97), (0.16, 0.10, 0.09)),
    ("spine_01", (0.0, 0.0, 1.125), (0.14, 0.09, 0.075)),
    ("spine_02", (0.0, 0.0, 1.275), (0.16, 0.10, 0.075)),
    ("spine_03", (0.0, 0.0, 1.425), (0.18, 0.11, 0.075)),
    ("neck_01", (0.0, 0.0, 1.55), (0.05, 0.05, 0.05)),
    ("head", (0.0, -0.01, 1.70), (0.09, 0.10, 0.10)),
    ("head", (0.0, -0.12, 1.70), (0.02, 0.02, 0.02)),  # a nose, so the facing is visible
]
_SIDE_BOXES = [
    ("upperarm", (0.32, 0.0, 1.45), (0.14, 0.05, 0.05)),
    ("lowerarm", (0.59, 0.0, 1.45), (0.13, 0.04, 0.04)),
    ("hand", (0.80, 0.0, 1.45), (0.08, 0.045, 0.02)),
    ("thigh", (0.10, 0.0, 0.725), (0.07, 0.07, 0.225)),
    ("calf", (0.10, 0.0, 0.29), (0.055, 0.055, 0.21)),
    ("foot", (0.10, -0.08, 0.04), (0.05, 0.13, 0.04)),
]

CLIPS = ("Idle_Loop", "Jog_Fwd_Loop", "Jump_Start", "Roll", "Roll_RM", "Hit_Chest", "Dash_NoRoot")
CLIP_LAST_FRAME = {"Idle_Loop": 61, "Jog_Fwd_Loop": 21, "Jump_Start": 13, "Roll": 31,
                   "Roll_RM": 31, "Hit_Chest": 16, "Dash_NoRoot": 11}
ROLL_DISTANCE_M = 3.0
DASH_DISTANCE_M = 2.0


def bone_table():
    rows = list(_CENTRE)
    for suffix, sign in (("_l", 1.0), ("_r", -1.0)):
        for base in _SIDE_ORDER:
            head, tail, parent = _SIDE[base]
            parent_name = parent if parent in ("spine_03", "pelvis") else parent + suffix
            rows.append((base + suffix, (head[0] * sign, head[1], head[2]),
                         (tail[0] * sign, tail[1], tail[2]), parent_name))
    return rows


def box_table():
    rows = list(_CENTRE_BOXES)
    for suffix, sign in (("_l", 1.0), ("_r", -1.0)):
        for base, centre, half in _SIDE_BOXES:
            rows.append((base + suffix, (centre[0] * sign, centre[1], centre[2]), half))
    return rows


def truth():
    """What the generated files are known to contain."""
    return {
        "fps": FPS,
        "height_m": HEIGHT_M,
        "bone_count": len(bone_table()),
        "root_bone": "root",
        "max_depth": 8,  # root(0) > pelvis > spine_01 > spine_02 > spine_03 > clavicle > upperarm > lowerarm > hand(8)
        "triangles": 12 * len(box_table()),
        "clips": {name: CLIP_LAST_FRAME[name] for name in CLIPS},
        "root_motion_clips": {"Roll_RM": ROLL_DISTANCE_M},
        "hips_only_clips": {"Dash_NoRoot": DASH_DISTANCE_M},
        "facing": "-Y",
    }


# --------------------------------------------------------------------------

def _build_character():
    import bpy
    from mathutils import Vector

    scene = common.reset_scene(FPS)
    data = bpy.data.armatures.new("SelfTestSkeleton")
    armature = bpy.data.objects.new("Armature", data)
    scene.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode='EDIT')
    for name, head, tail, parent in bone_table():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = Vector(head), Vector(tail)
        bone.roll = 0.0
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')

    vertices, faces, owners = [], [], []
    quad_order = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    for bone, centre, half in box_table():
        base = len(vertices)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    vertices.append((centre[0] + sx * half[0], centre[1] + sy * half[1], centre[2] + sz * half[2]))
                    owners.append(bone)
        faces.extend(tuple(base + i for i in quad) for quad in quad_order)
    mesh = bpy.data.meshes.new("SelfTestBody")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate()
    mesh.update()
    body = bpy.data.objects.new("SelfTestBody", mesh)
    scene.collection.objects.link(body)
    material = bpy.data.materials.new("M_SelfTest_Grey")
    material.diffuse_color = (0.55, 0.55, 0.55, 1.0)
    mesh.materials.append(material)
    for name, _head, _tail, _parent in bone_table():
        body.vertex_groups.new(name=name)
    for index, bone in enumerate(owners):
        body.vertex_groups[bone].add([index], 1.0, 'REPLACE')
    body.parent = armature
    modifier = body.modifiers.new("Armature", 'ARMATURE')
    modifier.object = armature
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'
    return scene, armature, body


def _world_rotation(armature, bone_name, axis, degrees):
    """Quaternion for a pose bone that turns it about a world axis (rest frame)."""
    from mathutils import Matrix
    rest = armature.data.bones[bone_name].matrix_local.to_3x3()
    turn = Matrix.Rotation(math.radians(degrees), 3, axis)
    return (rest.inverted() @ turn @ rest).to_quaternion()


def _world_offset(armature, bone_name, offset):
    from mathutils import Vector
    rest = armature.data.bones[bone_name].matrix_local.to_3x3()
    return rest.inverted() @ Vector(offset)


def _pose(armature, frame, rotations=None, offsets=None):
    """Key every bone at `frame`. rotations: {bone: [(axis, degrees), ...]} applied
    in order (first entry first); offsets: {bone: (x, y, z) world metres}."""
    from mathutils import Quaternion
    rotations = rotations or {}
    offsets = offsets or {}
    for pose_bone in armature.pose.bones:
        quat = Quaternion()
        for axis, degrees in rotations.get(pose_bone.name, []):
            quat = _world_rotation(armature, pose_bone.name, axis, degrees) @ quat
        pose_bone.rotation_quaternion = quat
        pose_bone.location = _world_offset(armature, pose_bone.name, offsets.get(pose_bone.name, (0.0, 0.0, 0.0)))
        pose_bone.keyframe_insert("rotation_quaternion", frame=frame)
        pose_bone.keyframe_insert("location", frame=frame)


def _arms_down(extra_l=None, extra_r=None):
    """Arms lowered from the T-pose to the sides, with optional extra turns."""
    return {
        "upperarm_l": [("Y", 72.0)] + list(extra_l or []),
        "upperarm_r": [("Y", -72.0)] + list(extra_r or []),
    }


def _merge(*parts):
    merged = {}
    for part in parts:
        for key, value in part.items():
            merged.setdefault(key, [])
            merged[key] = merged[key] + list(value)
    return merged


def _make_clips(armature):
    import bpy
    actions = {}

    def begin(name):
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        armature.animation_data_create()
        armature.animation_data.action = action
        actions[name] = action
        return action

    # Idle_Loop: two seconds, a slow side sway, first pose = last pose.
    begin("Idle_Loop")
    for frame, lean in ((1, 0.0), (16, 3.0), (31, 0.0), (46, -3.0), (61, 0.0)):
        _pose(armature, frame, _merge(_arms_down(), {"spine_02": [("Y", lean)], "head": [("Y", -lean)]}))

    # Jog_Fwd_Loop: 20 frames per cycle, in place.
    begin("Jog_Fwd_Loop")
    for frame, phase in ((1, 0.0), (6, 0.25), (11, 0.5), (16, 0.75), (21, 1.0)):
        swing = math.sin(phase * 2.0 * math.pi)
        lift = math.cos(phase * 2.0 * math.pi)
        rotations = _merge(
            _arms_down(extra_l=[("X", 30.0 * swing)], extra_r=[("X", -30.0 * swing)]),
            {
                "spine_01": [("X", 8.0)],
                "thigh_l": [("X", -35.0 * swing)], "thigh_r": [("X", 35.0 * swing)],
                "calf_l": [("X", 35.0 + 30.0 * lift)], "calf_r": [("X", 35.0 - 30.0 * lift)],
                "lowerarm_l": [("X", -50.0)], "lowerarm_r": [("X", -50.0)],
            })
        bob = 0.03 * math.cos(phase * 4.0 * math.pi)
        _pose(armature, frame, rotations, {"pelvis": (0.0, 0.0, bob - 0.03)})

    # Jump_Start: crouch, then push off.
    begin("Jump_Start")
    _pose(armature, 1, _arms_down())
    _pose(armature, 6, _merge(_arms_down(extra_l=[("X", 35.0)], extra_r=[("X", 35.0)]),
                              {"thigh_l": [("X", -60.0)], "thigh_r": [("X", -60.0)],
                               "calf_l": [("X", 95.0)], "calf_r": [("X", 95.0)], "spine_01": [("X", 25.0)]}),
          {"pelvis": (0.0, 0.0, -0.28)})
    _pose(armature, 13, {"upperarm_l": [("Y", -55.0)], "upperarm_r": [("Y", 55.0)],
                         "foot_l": [("X", 35.0)], "foot_r": [("X", 35.0)]},
          {"pelvis": (0.0, 0.0, 0.12)})

    # Roll (in place) and Roll_RM (the root bone travels 3 m forward, which is -Y).
    for name, travel in (("Roll", 0.0), ("Roll_RM", ROLL_DISTANCE_M)):
        begin(name)
        tuck = {"thigh_l": [("X", -110.0)], "thigh_r": [("X", -110.0)],
                "calf_l": [("X", 125.0)], "calf_r": [("X", 125.0)],
                "spine_01": [("X", 30.0)], "spine_02": [("X", 25.0)], "head": [("X", 25.0)]}
        steps = ((1, 0.0, 0.0, 0.0), (6, 60.0, -0.35, 0.10), (11, 150.0, -0.55, 0.35), (16, 210.0, -0.55, 0.60),
                 (21, 290.0, -0.50, 0.82), (26, 340.0, -0.25, 0.95), (31, 360.0, 0.0, 1.0))
        for frame, turn, drop, progress in steps:
            amount = 0.0 if frame in (1, 31) else 1.0
            rotations = _merge(_arms_down(extra_l=[("X", -40.0 * amount)], extra_r=[("X", -40.0 * amount)]),
                               {key: [(axis, deg * amount) for axis, deg in value] for key, value in tuck.items()},
                               {"pelvis": [("X", turn)]})
            _pose(armature, frame, rotations,
                  {"pelvis": (0.0, 0.0, drop), "root": (0.0, -travel * progress, 0.0)})

    # Hit_Chest: a short flinch backwards and recovery.
    begin("Hit_Chest")
    _pose(armature, 1, _arms_down())
    _pose(armature, 4, _merge(_arms_down(extra_l=[("X", -25.0)], extra_r=[("X", -25.0)]),
                              {"spine_02": [("X", -22.0)], "head": [("X", 14.0)], "thigh_l": [("X", 12.0)]}),
          {"pelvis": (0.0, 0.06, -0.03)})
    _pose(armature, 16, _arms_down())

    # Dash_NoRoot: the pelvis travels 2 m forward but the root bone stays put.
    # This is the pattern Unreal cannot use as root motion.
    begin("Dash_NoRoot")
    lean = {"spine_01": [("X", 20.0)], "thigh_l": [("X", -40.0)], "calf_l": [("X", 50.0)], "thigh_r": [("X", 25.0)]}
    _pose(armature, 1, _arms_down())
    _pose(armature, 6, _merge(_arms_down(extra_l=[("X", 40.0)], extra_r=[("X", 40.0)]), lean),
          {"pelvis": (0.0, -DASH_DISTANCE_M * 0.6, -0.08)})
    _pose(armature, 11, _arms_down(), {"pelvis": (0.0, -DASH_DISTANCE_M, 0.0)})

    # Park every clip on its own NLA track so the glTF exporter writes them all.
    data = armature.animation_data
    data.action = None
    for name in CLIPS:
        track = data.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 1, actions[name])
        strip.name = name
        track.mute = True
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pose_bone.location = (0.0, 0.0, 0.0)
    return actions


def build(out_dir):
    """Create the fixture files. Returns a dict of the paths written."""
    import bpy

    pack_dir = os.path.join(out_dir, PACK_NAME)
    engine_dir = os.path.join(pack_dir, "Unreal-Godot")
    os.makedirs(engine_dir, exist_ok=True)
    scene, armature, body = _build_character()
    _make_clips(armature)
    scene.frame_start, scene.frame_end = 1, max(CLIP_LAST_FRAME.values())

    for obj in bpy.data.objects:
        obj.select_set(obj in (armature, body))
    bpy.context.view_layer.objects.active = armature

    paths = {"pack_dir": pack_dir}
    paths["glb"] = os.path.join(engine_dir, "SelfTest_Anims.glb")
    bpy.ops.export_scene.gltf(
        filepath=paths["glb"], export_format='GLB', use_selection=True,
        export_animations=True, export_animation_mode='ACTIONS', export_nla_strips=True,
        export_force_sampling=True, export_optimize_animation_size=False,
        export_frame_range=False, export_anim_slide_to_zero=True, export_yup=True)

    # FBX A: Blender's default scale handling. The file says "centimetres" and
    # the Armature node carries a scale of 100.
    paths["fbx_default"] = os.path.join(engine_dir, "SelfTest_Anims_DefaultScale.fbx")
    # FBX B: "FBX Units Scale". The file says "metres" and no node is scaled.
    paths["fbx_units"] = os.path.join(engine_dir, "SelfTest_Anims_UnitsScale.fbx")
    for key, scale_option in (("fbx_default", 'FBX_SCALE_NONE'), ("fbx_units", 'FBX_SCALE_UNITS')):
        bpy.ops.export_scene.fbx(
            filepath=paths[key], use_selection=True, object_types={'ARMATURE', 'MESH'},
            apply_unit_scale=True, apply_scale_options=scale_option,
            add_leaf_bones=False, use_armature_deform_only=True,
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=True, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
            axis_forward='-Z', axis_up='Y')

    paths["licence"] = os.path.join(pack_dir, "License.txt")
    with open(paths["licence"], "w", encoding="utf-8", newline="\n") as handle:
        handle.write("Self-test fixture generated by make_selftest_fixture.py in this project.\n"
                     "It is not third-party material and carries no third-party licence.\n")

    paths["zip"] = os.path.join(out_dir, "selftest_pack.zip")
    with zipfile.ZipFile(paths["zip"], "w", zipfile.ZIP_DEFLATED) as archive:
        for base, dirs, files in os.walk(pack_dir):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(base, name)
                arcname = os.path.relpath(full, out_dir).replace(os.sep, "/")
                info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 25, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(full, "rb") as source:
                    archive.writestr(info, source.read())
    return paths


def main():
    parser = argparse.ArgumentParser(description="Build the synthetic self-test character and clips.")
    parser.add_argument("--out-dir", default=os.path.join(tempfile.gettempdir(), "animlib_selftest"),
                        help="folder for the generated files (default: system temp folder)")
    args = parser.parse_args(common.script_args())
    paths = build(os.path.abspath(args.out_dir))
    for key in sorted(paths):
        size = os.path.getsize(paths[key]) if os.path.isfile(paths[key]) else 0
        print(f"fixture {key}: {paths[key]} ({size} bytes)")


if __name__ == "__main__":
    main()
