"""Small rigs built in code for the tests.

good_rig() makes a rig that breaks no rule. Each test then breaks one thing.
The rig is deliberately tiny (six deform bones, a 16-vertex box) so the
tests run in a few seconds.
"""

import math

import bpy
from mathutils import Quaternion, Vector

FRONT = Vector((0.0, -1.0, 0.0))

# name, parent, head, tail (metres). Roll: local Z to the front, root identity.
BONES = [
    ("root", None, (0, 0, 0), (0, 0.25, 0)),
    ("pelvis", "root", (0, 0, 1.0), (0, 0, 1.2)),
    ("spine_01", "pelvis", (0, 0, 1.2), (0, 0, 1.5)),
    ("upperarm_l", "spine_01", (0.2, 0, 1.4), (0.5, 0, 1.4)),
    ("lowerarm_l", "upperarm_l", (0.5, 0, 1.4), (0.8, 0, 1.4)),
    ("hand_l", "lowerarm_l", (0.8, 0, 1.4), (0.95, 0, 1.4)),
]


class Rig:
    """Handles to the pieces of a test rig."""

    def __init__(self, scene, arm, mesh, action):
        self.scene = scene
        self.arm = arm
        self.mesh = mesh
        self.action = action


def edit_bones(arm_obj):
    """Enter Edit Mode on the armature and return its edit bones."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    return arm_obj.data.edit_bones


def done_editing():
    bpy.ops.object.mode_set(mode='OBJECT')


def add_bone(arm_obj, name, parent, head, tail, deform=True, scale=1.0):
    bones = edit_bones(arm_obj)
    bone = bones.new(name)
    bone.head = Vector(head) * scale
    bone.tail = Vector(tail) * scale
    if name == "root":
        bone.roll = 0.0
    else:
        bone.align_roll(FRONT)
    bone.use_deform = deform
    if parent:
        bone.parent = bones[parent]
    done_editing()
    arm_obj.pose.bones[name].rotation_mode = 'QUATERNION'


def key_rotation(arm_obj, bone, frame, axis=(1, 0, 0), degrees=0.0):
    pose_bone = arm_obj.pose.bones[bone]
    pose_bone.rotation_mode = 'QUATERNION'
    pose_bone.rotation_quaternion = Quaternion(axis, math.radians(degrees))
    pose_bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone)


def key_location(arm_obj, bone, frame, location):
    pose_bone = arm_obj.pose.bones[bone]
    pose_bone.location = location
    pose_bone.keyframe_insert("location", frame=frame, group=bone)


def new_action(arm_obj, name):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = action
    return action


def reset_pose(arm_obj):
    for pose_bone in arm_obj.pose.bones:
        pose_bone.location = (0, 0, 0)
        pose_bone.rotation_quaternion = Quaternion()
        pose_bone.scale = (1, 1, 1)


def good_rig(armature_name="Armature", mesh_name="SK_Test", unit_scale=1.0, first_frame=0, fps=30):
    """Build a rig that passes every check. unit_scale 0.01 builds it 100 times larger."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = unit_scale
    size = 1.0 / (unit_scale * 100.0) * 100.0 if unit_scale != 1.0 else 1.0   # 100 for a centimetre scene

    armature = bpy.data.armatures.new("TestSkeleton")
    arm = bpy.data.objects.new(armature_name, armature)
    scene.collection.objects.link(arm)
    for name, parent, head, tail in BONES:
        add_bone(arm, name, parent, head, tail, scale=size)

    # A box from the ground to 1.8, in two halves: the lower follows the pelvis, the upper the spine.
    mesh = bpy.data.meshes.new(mesh_name)
    verts, faces = [], []
    half = 0.15 * size
    for level in (0.0, 0.9, 1.8):
        z = level * size
        verts += [(-half, -half, z), (half, -half, z), (half, half, z), (-half, half, z)]
    for ring in (0, 1):
        a, b = ring * 4, ring * 4 + 4
        for i in range(4):
            j = (i + 1) % 4
            faces.append((a + i, a + j, b + j, b + i))
    faces.append((3, 2, 1, 0))
    faces.append((8, 9, 10, 11))
    mesh.from_pydata(verts, [], faces)
    mesh_obj = bpy.data.objects.new(mesh_name, mesh)
    scene.collection.objects.link(mesh_obj)
    lower = mesh_obj.vertex_groups.new(name="pelvis")
    upper = mesh_obj.vertex_groups.new(name="spine_01")
    lower.add(range(0, 8), 1.0, 'REPLACE')
    upper.add(range(8, 12), 1.0, 'REPLACE')
    modifier = mesh_obj.modifiers.new("Armature", 'ARMATURE')
    modifier.object = arm
    mesh_obj.parent = arm

    # One clip: the root travels 2 m ahead, the arm swings forward 90 degrees.
    action = new_action(arm, "A_Test_Step")
    last_frame = first_frame + 20
    for bone in arm.pose.bones:
        key_rotation(arm, bone.name, first_frame)
        key_rotation(arm, bone.name, last_frame)
    key_rotation(arm, "upperarm_l", last_frame, (1, 0, 0), 90.0)
    key_location(arm, "root", first_frame, (0, 0, 0))
    key_location(arm, "root", last_frame, (0, -2.0 * size, 0))
    reset_pose(arm)
    scene.frame_start, scene.frame_end = first_frame, last_frame
    scene.frame_set(first_frame)
    bpy.context.view_layer.update()
    return Rig(scene, arm, mesh_obj, action)
