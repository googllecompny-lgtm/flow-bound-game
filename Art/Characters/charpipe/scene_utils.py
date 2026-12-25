"""Small helpers shared by the validator, the export tool and the checks.

They hide the parts of Blender's Python API that changed in Blender 4.4 and
5.0 (Actions with slots, layers and channel bags), so the other modules read
as plain rules.
"""

from __future__ import annotations

import math
import re

import bpy

_BONE_PATH = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\.(.+)$')

# Object-level channels that move, turn or scale the whole armature object.
OBJECT_TRANSFORM_PATHS = (
    "location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale",
    "delta_location", "delta_rotation_euler", "delta_rotation_quaternion", "delta_scale",
)


# ---------------------------------------------------------------------------
# Scene and context
# ---------------------------------------------------------------------------

def make_scene_active(scene):
    """Make `scene` the scene that operators and the dependency graph use."""
    window = bpy.context.window
    if window is None:
        windows = bpy.context.window_manager.windows
        window = windows[0] if windows else None
    if window is not None and window.scene != scene:
        window.scene = scene
    return scene


def scene_fps(scene):
    """Frames per second of a scene as a float (fps divided by fps_base)."""
    return scene.render.fps / scene.render.fps_base


def set_mode_object():
    """Leave edit or pose mode if an object is active (safe to call any time)."""
    active = bpy.context.view_layer.objects.active
    if active is not None and active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


# ---------------------------------------------------------------------------
# Armature and meshes
# ---------------------------------------------------------------------------

def deform_bones(arm_obj):
    """Bones that carry the Deform flag, in the armature's own order."""
    return [bone for bone in arm_obj.data.bones if bone.use_deform]


def armature_modifiers(mesh_obj, arm_obj=None):
    """Armature modifiers of a mesh object (only those aimed at arm_obj if given)."""
    return [mod for mod in mesh_obj.modifiers
            if mod.type == 'ARMATURE' and (arm_obj is None or mod.object == arm_obj)]


def skinned_meshes(arm_obj, scene):
    """Mesh objects of the scene that the armature deforms.

    A mesh counts when it has an Armature modifier aimed at the armature, or
    when it is parented to the armature with the parent type "Armature".
    """
    found = []
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        if armature_modifiers(obj, arm_obj):
            found.append(obj)
        elif obj.parent == arm_obj and obj.parent_type == 'ARMATURE':
            found.append(obj)
    found.sort(key=lambda o: o.name)
    return found


def is_identity_transform(obj, tolerance):
    """True when the object's own location, rotation and scale are 0, 0 and 1."""
    return not describe_transform_problems(obj, tolerance)


def describe_transform_problems(obj, tolerance):
    """Return plain-word descriptions of what is not applied on an object."""
    problems = []
    if any(abs(v) > tolerance for v in obj.location):
        problems.append("location is (%.4g, %.4g, %.4g) instead of 0" % tuple(obj.location))
    rot = obj.matrix_basis.to_quaternion()
    angle = 2.0 * math.acos(max(-1.0, min(1.0, abs(rot.w))))
    if angle > tolerance:
        problems.append("rotation is %.4g degrees instead of 0" % math.degrees(angle))
    if any(abs(v - 1.0) > tolerance for v in obj.scale):
        problems.append("scale is (%.6g, %.6g, %.6g) instead of 1" % tuple(obj.scale))
    return problems


def world_matrix_is_identity(obj, tolerance):
    """True when the object ends up exactly at the world origin, unrotated, unscaled."""
    matrix = obj.matrix_world
    for row in range(4):
        for col in range(4):
            expected = 1.0 if row == col else 0.0
            if abs(matrix[row][col] - expected) > tolerance:
                return False
    return True


# ---------------------------------------------------------------------------
# Actions (Blender 4.4+ / 5.x: slots, layers, strips, channel bags)
# ---------------------------------------------------------------------------

def iter_channelbags(action):
    """Yield every channel bag (the F-curves of one slot) of an action."""
    for layer in action.layers:
        for strip in layer.strips:
            for channelbag in getattr(strip, "channelbags", ()):
                yield channelbag


def parse_bone_path(data_path):
    """Split 'pose.bones["name"].location' into ("name", "location"), else None."""
    match = _BONE_PATH.match(data_path)
    if not match:
        return None
    return bpy.utils.unescape_identifier(match.group(1)), match.group(2)


def find_action_channelbag(action, arm_obj):
    """Pick the channel bag of `action` that animates the armature.

    Returns None when the action has nothing for this armature. With several
    candidates, the one that animates the most bones of the armature wins and
    a slot that is named after the object wins a tie.
    """
    bone_names = set(arm_obj.data.bones.keys())
    best = None
    best_score = 0.0
    for channelbag in iter_channelbags(action):
        slot = channelbag.slot
        if slot is None or slot.target_id_type not in {'OBJECT', 'UNSPECIFIED'}:
            continue
        score = 0.0
        for fcurve in channelbag.fcurves:
            parsed = parse_bone_path(fcurve.data_path)
            if parsed is not None:
                if parsed[0] in bone_names:
                    score += 1.0
            elif fcurve.data_path in OBJECT_TRANSFORM_PATHS:
                score += 0.01
        if score <= 0.0:
            continue
        if slot.identifier == "OB" + arm_obj.name:
            score += 0.001
        if score > best_score:
            best, best_score = channelbag, score
    return best


def actions_for_armature(arm_obj, names=None):
    """Return [(action, channelbag)] for every action that animates the armature.

    `names`, if given, limits the result to those action names and keeps
    their order. Unknown names raise KeyError so a typo is not silent.
    """
    if names:
        result = []
        for name in names:
            action = bpy.data.actions.get(name)
            if action is None:
                raise KeyError("No action named '%s' in this file" % name)
            result.append((action, find_action_channelbag(action, arm_obj)))
        return result
    result = []
    for action in sorted(bpy.data.actions, key=lambda a: a.name):
        channelbag = find_action_channelbag(action, arm_obj)
        if channelbag is not None:
            result.append((action, channelbag))
    return result


def channelbag_key_range(channelbag):
    """First and last keyed frame of a channel bag, or None without keys."""
    low, high = math.inf, -math.inf
    for fcurve in channelbag.fcurves:
        points = fcurve.keyframe_points
        if len(points) == 0:
            continue
        low = min(low, points[0].co[0])
        high = max(high, points[len(points) - 1].co[0])
    if low is math.inf:
        return None
    return low, high


def action_frame_range(action, channelbag):
    """The frame range to export for an action, or None when it has no keys.

    A range typed into the action's "Manual Frame Range" wins; otherwise it
    is the first to the last keyed frame.
    """
    if channelbag is None:
        return None
    key_range = channelbag_key_range(channelbag)
    if key_range is None:
        return None
    if action.use_frame_range:
        return float(action.frame_start), float(action.frame_end)
    return key_range


def assign_action(obj, action, slot=None):
    """Make `action` (and its slot) the active animation of an object."""
    anim = obj.animation_data or obj.animation_data_create()
    anim.action = action
    if action is not None and slot is not None:
        anim.action_slot = slot
    return anim


def new_action_for_object(name, obj):
    """Create an empty action with one slot for `obj`. Returns (action, channelbag)."""
    action = bpy.data.actions.new(name)
    slot = action.slots.new(id_type='OBJECT', name=obj.name)
    layer = action.layers.new("Layer")
    strip = layer.strips.new(type='KEYFRAME')
    channelbag = strip.channelbag(slot, ensure=True)
    return action, channelbag


# ---------------------------------------------------------------------------
# Pose state
# ---------------------------------------------------------------------------

def reset_pose_to_rest(obj):
    """Put every pose bone of an armature object back to its rest values.

    A channel that an action does not key keeps whatever value the pose had
    before the action was assigned. Tools that play several actions one after
    the other call this first, so that such a channel reads as "rest" and not
    as a leftover of the action played before.
    """
    if obj is None or obj.type != 'ARMATURE':
        return
    for pose_bone in obj.pose.bones:
        pose_bone.location = (0.0, 0.0, 0.0)
        pose_bone.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pose_bone.rotation_euler = (0.0, 0.0, 0.0)
        pose_bone.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0)
        pose_bone.scale = (1.0, 1.0, 1.0)


class PoseState:
    """Remembers the action and the pose of an object so a tool can put them back."""

    def __init__(self, obj):
        self.obj = obj
        anim = obj.animation_data
        self.had_animation_data = anim is not None
        self.action = anim.action if anim else None
        self.slot = anim.action_slot if anim and self.action else None
        self.bones = {}
        if obj.type == 'ARMATURE':
            for pose_bone in obj.pose.bones:
                self.bones[pose_bone.name] = (
                    tuple(pose_bone.location), tuple(pose_bone.rotation_quaternion), tuple(pose_bone.rotation_euler),
                    tuple(pose_bone.rotation_axis_angle), tuple(pose_bone.scale))

    def restore(self):
        obj = self.obj
        if self.had_animation_data or obj.animation_data is not None:
            assign_action(obj, self.action, self.slot)
        if obj.type == 'ARMATURE':
            for pose_bone in obj.pose.bones:
                saved = self.bones.get(pose_bone.name)
                if saved is None:
                    continue
                (pose_bone.location, pose_bone.rotation_quaternion, pose_bone.rotation_euler,
                 pose_bone.rotation_axis_angle, pose_bone.scale) = saved


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def evaluated_pose(arm_obj, bone_names):
    """Armature-space matrices of the named bones as currently evaluated.

    Constraints, drivers and inverse kinematics are included, because the
    values come from the evaluated copy of the object.
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_eval = arm_obj.evaluated_get(depsgraph)
    pose_bones = arm_eval.pose.bones
    return {name: pose_bones[name].matrix.copy() for name in bone_names}
