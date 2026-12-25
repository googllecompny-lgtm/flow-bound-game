"""The export tool: bake a rig to a clean game skeleton and write FBX files.

What it does, in order:

1. Reads the deform bones of the chosen armature (any rig: hand-made, a
   game rig constrained to a Rigify rig, an Auto-Rig Pro export skeleton).
2. Builds a temporary copy in a temporary scene that obeys every export
   rule by construction: an armature object named exactly "Armature" with
   location 0, rotation 0 and scale 1; only the deform bones; sizes
   rescaled to centimetres with Unit Scale 0.01; meshes with their
   transforms and modifiers applied.
3. Bakes each action, frame by frame, from the evaluated pose of the source
   rig (so constraints and drivers are included) to plain location and
   rotation keys on the copy. Each action starts from the rest pose, so a
   channel it does not key is exported at its rest value.
4. Writes one FBX with the mesh and the skeleton, and one FBX per action
   with the skeleton and that action only, over its exact frame range
   (moved so that the file's clock starts at zero; the length is unchanged).
5. Writes export_manifest.json, which records what was measured in the
   source rig. The round-trip check compares the FBX files against it.

The source objects are not changed. (Objects whose names collide with the
names the FBX needs are renamed for the duration of the export and renamed
back before the function returns.)

Use from Python:

    from charpipe import export
    manifest = export.export_character(scene, armature_object, "out/folder")

or from the command line with Art/Characters/export_character.py.
"""

from __future__ import annotations

import json
import math
import os

import bpy
from mathutils import Matrix, Vector

from . import rules
from .scene_utils import (PoseState, action_frame_range, actions_for_armature, armature_modifiers, assign_action,
                          deform_bones, make_scene_active, new_action_for_object, reset_pose_to_rest, scene_fps,
                          set_mode_object, skinned_meshes)

TOOL_VERSION = "1.0"
_TEMP_SUFFIX = "__exportsource"


class ExportError(Exception):
    """A problem that stops the export, worded for the person running it."""


# ---------------------------------------------------------------------------
# Reading the source rig
# ---------------------------------------------------------------------------

def unit_factor_to_cm(scene):
    """How many centimetres one scene unit is (100 for metres, 1 for centimetres)."""
    # Blender stores the unit scale as a 32-bit number (0.01 reads back as 0.0099999998), hence the rounding.
    return round(scene.unit_settings.scale_length * rules.CM_PER_METRE, 6)


def _rigid(matrix):
    """The matrix without scale: rotation and position only."""
    loc, rot, _scale = matrix.decompose()
    return Matrix.Translation(loc) @ rot.to_matrix().to_4x4()


def export_skeleton_table(arm_obj):
    """The skeleton that will be written: deform bones only, parents before children.

    Returns [(bone name, parent name or None)]. The parent of a deform bone
    is its nearest ancestor that is also a deform bone.
    """
    bones = arm_obj.data.bones
    deform_names = {bone.name for bone in deform_bones(arm_obj)}
    parent_of = {}
    for name in deform_names:
        parent = bones[name].parent
        while parent is not None and parent.name not in deform_names:
            parent = parent.parent
        parent_of[name] = parent.name if parent is not None else None

    ordered, done = [], set()

    def visit(name):
        if name in done:
            return
        if parent_of[name] is not None:
            visit(parent_of[name])
        done.add(name)
        ordered.append((name, parent_of[name]))

    for bone in bones:   # keeps the armature's own order wherever the hierarchy allows
        if bone.name in deform_names:
            visit(bone.name)
    return ordered


def _world_rest(arm_obj, to_cm):
    """Rest matrices of the deform bones in world space, in centimetres, without scale."""
    world = arm_obj.matrix_world
    scale = world.to_scale()
    mean_scale = (abs(scale.x) + abs(scale.y) + abs(scale.z)) / 3.0
    result = {}
    for bone in deform_bones(arm_obj):
        matrix = _rigid(world @ bone.matrix_local)
        matrix.translation = matrix.translation * to_cm
        result[bone.name] = (matrix, bone.length * mean_scale * to_cm)
    return result


def _sample_world_pose(arm_obj, bone_names, to_cm):
    """Evaluated world matrices of the named bones now, in centimetres, without scale."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = arm_obj.evaluated_get(depsgraph)
    world = evaluated.matrix_world
    pose_bones = evaluated.pose.bones
    result = {}
    for name in bone_names:
        matrix = _rigid(world @ pose_bones[name].matrix)
        matrix.translation = matrix.translation * to_cm
        result[name] = matrix
    return result


# ---------------------------------------------------------------------------
# Building the clean copy
# ---------------------------------------------------------------------------

class _TemporaryNames:
    """Frees names the export needs and gives them back afterwards."""

    def __init__(self):
        self._renamed = []

    def free(self, collection, name):
        existing = collection.get(name)
        if existing is not None:
            existing.name = name + _TEMP_SUFFIX
            self._renamed.append((existing, name))

    def restore(self):
        for datablock, name in reversed(self._renamed):
            try:
                datablock.name = name
            except ReferenceError:
                pass
        self._renamed = []


def _new_export_scene(source_scene, name):
    scene = bpy.data.scenes.new(name)
    scene.render.fps = source_scene.render.fps
    scene.render.fps_base = source_scene.render.fps_base
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = rules.UNIT_SCALE_CENTIMETRES
    scene.unit_settings.length_unit = 'CENTIMETERS'
    return scene


def _build_clean_armature(export_scene, table, rest):
    """Create the armature object named 'Armature' with the deform bones only."""
    armature = bpy.data.armatures.new("ExportSkeleton")
    obj = bpy.data.objects.new(rules.ARMATURE_NAME, armature)
    if obj.name != rules.ARMATURE_NAME:
        raise ExportError("Could not name the export armature '%s' (got '%s')." % (rules.ARMATURE_NAME, obj.name))
    export_scene.collection.objects.link(obj)
    make_scene_active(export_scene)
    set_mode_object()
    for other in bpy.context.view_layer.objects:
        other.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    edit_bones = armature.edit_bones
    for name, parent in table:
        matrix, length = rest[name]
        bone = edit_bones.new(name)
        if bone.name != name:
            raise ExportError("Could not create a bone named '%s'." % name)
        bone.head = (0.0, 0.0, 0.0)
        bone.tail = (0.0, max(length, 1e-3), 0.0)
        bone.matrix = matrix
        bone.use_deform = True
        bone.use_connect = False
        if parent is not None:
            bone.parent = edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pose_bone in obj.pose.bones:
        pose_bone.rotation_mode = 'QUATERNION'

    # Self-check: the copy's rest pose must equal the source's, bone for bone.
    worst = 0.0
    for name, _parent in table:
        got = armature.bones[name].matrix_local
        want = rest[name][0]
        worst = max(worst, (got.translation - want.translation).length)
        for axis in range(3):
            worst = max(worst, (got.to_3x3().col[axis] - want.to_3x3().col[axis]).length)
    if worst > 1e-3:
        raise ExportError("Internal error: the copied skeleton differs from the source rest pose by %.5f." % worst)
    return obj


def _copy_mesh(source_scene, export_scene, arm_obj, clean_arm, mesh_obj, name, to_cm):
    """Copy a skinned mesh with modifiers and transforms applied, in centimetres."""
    make_scene_active(source_scene)
    old_position = arm_obj.data.pose_position
    arm_obj.data.pose_position = 'REST'     # the Armature modifier then leaves the mesh as modelled
    try:
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = mesh_obj.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
        world = mesh_obj.matrix_world.copy()
    finally:
        arm_obj.data.pose_position = old_position
        bpy.context.view_layer.update()
    mesh.name = name
    transform = Matrix.Scale(to_cm, 4) @ world
    mesh.transform(transform)
    if transform.determinant() < 0.0:
        mesh.flip_normals()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    if obj.name != name:
        raise ExportError("Could not name the export mesh '%s' (got '%s')." % (name, obj.name))
    export_scene.collection.objects.link(obj)
    for group in mesh_obj.vertex_groups:      # same order, so the stored weights keep their meaning
        obj.vertex_groups.new(name=group.name)
    modifier = obj.modifiers.new("Armature", 'ARMATURE')
    modifier.object = clean_arm
    modifier.use_vertex_groups = True
    modifier.use_bone_envelopes = False
    obj.parent = clean_arm
    return obj


def _mesh_stats(mesh_objects):
    """Triangle count, vertex count and bounds (centimetres) of the export meshes."""
    low = Vector((math.inf, math.inf, math.inf))
    high = Vector((-math.inf, -math.inf, -math.inf))
    triangles = vertices = 0
    for obj in mesh_objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        vertices += len(mesh.vertices)
        for vertex in mesh.vertices:
            for axis in range(3):
                low[axis] = min(low[axis], vertex.co[axis])
                high[axis] = max(high[axis], vertex.co[axis])
    if not mesh_objects or vertices == 0:
        return None
    return {
        "objects": [obj.name for obj in mesh_objects],
        "vertices": vertices,
        "triangles": triangles,
        "bounds_min_cm": [round(v, 4) for v in low],
        "bounds_max_cm": [round(v, 4) for v in high],
        "height_cm": round(high.z - low.z, 4),
    }


# ---------------------------------------------------------------------------
# Baking
# ---------------------------------------------------------------------------

def _bake_action(source_scene, export_scene, arm_obj, anim_obj, clean_arm, table, action, channelbag,
                 frame_range, to_cm):
    """Sample one action on the source rig and write plain keys to a new action on the copy.

    The baked keys start at frame 0 whatever the source's first frame is, so
    every animation file starts its clock at zero. The length is unchanged.

    Returns (baked action, {source frame: {bone: world matrix in cm}}).
    """
    start, end = frame_range
    names = [name for name, _parent in table]
    parent_of = dict(table)
    rest = {bone.name: bone.matrix_local.copy() for bone in clean_arm.data.bones}

    # Start every action from the rest pose: a channel the action does not key is
    # exported at its rest value, not at whatever the action played before left behind.
    # (export_character() puts the animator's own pose back when everything is written.)
    make_scene_active(source_scene)
    reset_pose_to_rest(arm_obj)
    reset_pose_to_rest(anim_obj)
    assign_action(anim_obj, action, channelbag.slot)
    samples = {}
    for frame in range(start, end + 1):
        source_scene.frame_set(frame)
        samples[frame] = _sample_world_pose(arm_obj, names, to_cm)

    baked, bag = new_action_for_object(action.name + "__baked", clean_arm)
    frames = list(range(start, end + 1))
    for name in names:
        parent = parent_of[name]
        if parent is None:
            rest_local_inv = rest[name].inverted()
        else:
            rest_local_inv = (rest[parent].inverted() @ rest[name]).inverted()
        locs, quats = [], []
        previous = None
        for frame in frames:
            pose = samples[frame]
            local = pose[name] if parent is None else pose[parent].inverted() @ pose[name]
            basis = rest_local_inv @ local
            loc, quat, _scale = basis.decompose()
            if previous is not None and previous.dot(quat) < 0.0:
                quat.negate()            # same rotation, written so that neighbours stay close
            previous = quat.copy()
            locs.append(loc)
            quats.append(quat)
        path = 'pose.bones["%s"].' % bpy.utils.escape_identifier(name)
        for prop, values, size in (("location", locs, 3), ("rotation_quaternion", quats, 4)):
            for index in range(size):
                fcurve = bag.fcurves.new(path + prop, index=index, group_name=name)
                points = fcurve.keyframe_points
                points.add(len(frames))
                flat = []
                for frame, value in zip(frames, values):
                    flat.extend((float(frame - start), value[index]))
                points.foreach_set("co", flat)
                for point in points:
                    point.interpolation = 'LINEAR'
                fcurve.update()
    baked.use_frame_range = True
    baked.frame_start = 0
    baked.frame_end = end - start
    return baked, samples


def _positions(sample, names):
    return {name: [round(v, 4) for v in sample[name].translation] for name in names}


# ---------------------------------------------------------------------------
# Writing FBX
# ---------------------------------------------------------------------------

def _write_fbx(export_scene, path, with_mesh, with_animation):
    make_scene_active(export_scene)
    set_mode_object()
    options = dict(rules.FBX_COMMON_OPTIONS)
    options["filepath"] = path
    options["object_types"] = {'ARMATURE', 'MESH'} if with_mesh else {'ARMATURE'}
    options["bake_anim"] = bool(with_animation)
    with bpy.context.temp_override(scene=export_scene, view_layer=export_scene.view_layers[0]):
        result = bpy.ops.export_scene.fbx(**options)
    if 'FINISHED' not in result:
        raise ExportError("Blender's FBX exporter did not finish for %s (result: %s)." % (path, sorted(result)))


def mesh_file_name(mesh_name):
    """SK_Name.fbx for a mesh called Name or SK_Name."""
    base = mesh_name if mesh_name.startswith(rules.PREFIX_SKELETAL_MESH) else rules.PREFIX_SKELETAL_MESH + mesh_name
    return _safe_file_name(base) + ".fbx"


def animation_file_name(action_name):
    """A_Name.fbx for an action called Name or A_Name."""
    base = action_name if action_name.startswith(rules.PREFIX_ANIMATION) else rules.PREFIX_ANIMATION + action_name
    return _safe_file_name(base) + ".fbx"


def _safe_file_name(name):
    return "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in name)


# ---------------------------------------------------------------------------
# The export
# ---------------------------------------------------------------------------

def export_character(scene, arm_obj, out_dir, mesh_objects=None, action_names=None, anim_object=None,
                     mesh_name=None, write_mesh=True, write_animations=True, source_label="", log=print):
    """Export the mesh FBX and one FBX per action. Returns the manifest (a dictionary).

    scene          the scene the rig lives in
    arm_obj        the armature object whose deform bones become the game skeleton
    out_dir        folder for the FBX files and export_manifest.json
    mesh_objects   meshes to export (default: every mesh the armature deforms)
    action_names   actions to export (default: every action that animates anim_object)
    anim_object    the object the actions are assigned to when that is not arm_obj
                   itself, for example the Rigify control rig that a game rig follows
    mesh_name      name of the mesh file and asset (default: the first mesh object's name)
    """
    if arm_obj is None or arm_obj.type != 'ARMATURE':
        raise ExportError("The object to export is not an armature.")
    anim_obj = anim_object or arm_obj
    make_scene_active(scene)
    set_mode_object()

    to_cm = unit_factor_to_cm(scene)
    table = export_skeleton_table(arm_obj)
    if not table:
        raise ExportError("The armature '%s' has no deform bones, so there is nothing to export." % arm_obj.name)
    names = [name for name, _parent in table]
    rest = _world_rest(arm_obj, to_cm)

    if mesh_objects is None:
        mesh_objects = skinned_meshes(arm_obj, scene)
    mesh_objects = list(mesh_objects)
    if write_mesh and not mesh_objects:
        raise ExportError("No mesh is skinned to the armature '%s'. Use --no-mesh to export animations only."
                          % arm_obj.name)
    for obj in mesh_objects:
        if not armature_modifiers(obj, arm_obj) and not (obj.parent == arm_obj and obj.parent_type == 'ARMATURE'):
            raise ExportError("The mesh '%s' is not skinned to the armature '%s'." % (obj.name, arm_obj.name))

    clips = []
    if write_animations:
        try:
            found = actions_for_armature(anim_obj, action_names)
        except KeyError as error:
            raise ExportError(str(error.args[0]))
        for action, channelbag in found:
            frame_range = action_frame_range(action, channelbag)
            if frame_range is None:
                raise ExportError("The action '%s' has no keys for '%s'." % (action.name, anim_obj.name))
            start, end = frame_range
            if abs(start - round(start)) > 1e-6 or abs(end - round(end)) > 1e-6:
                raise ExportError("The action '%s' starts or ends between frames (%.3f to %.3f)."
                                  % (action.name, start, end))
            if round(end) <= round(start):
                raise ExportError("The action '%s' is only one frame long." % action.name)
            clips.append((action, channelbag, (int(round(start)), int(round(end)))))

    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    fps = scene_fps(scene)

    mesh_names = [obj.name for obj in mesh_objects]
    source_arm_name = arm_obj.name
    if mesh_name is None and mesh_names:
        mesh_name = mesh_names[0]

    temp_names = _TemporaryNames()
    saved_poses = [PoseState(obj) for obj in ([arm_obj] if anim_obj == arm_obj else [arm_obj, anim_obj])]
    saved_frame = scene.frame_current
    export_scene = None
    created = []        # datablocks to delete at the end
    manifest = {
        "tool": "charpipe.export " + TOOL_VERSION,
        "blender": bpy.app.version_string,
        "source": source_label,
        "source_armature": source_arm_name,
        "source_animated_object": anim_obj.name,
        "armature_node": rules.ARMATURE_NAME,
        "root_bone": rules.ROOT_BONE,
        "frame_rate": fps,
        "units": {
            "source_unit_scale": scene.unit_settings.scale_length,
            "rescale_factor": to_cm,
            "file_unit": "centimetre",
            "note": "Positions below are in centimetres in Blender axes (Z up; the Unreal Y is the Blender -Y).",
        },
        "bones": [{"name": name, "parent": parent} for name, parent in table],
        "deform_bone_count": len(table),
        "rest_heads_cm": {name: [round(v, 4) for v in rest[name][0].translation] for name in names},
        "mesh": None,
        "animations": [],
    }

    try:
        temp_names.free(bpy.data.objects, rules.ARMATURE_NAME)
        for name in mesh_names:
            temp_names.free(bpy.data.objects, name)
            temp_names.free(bpy.data.meshes, name)

        export_scene = _new_export_scene(scene, "CharacterExport")
        clean_arm = _build_clean_armature(export_scene, table, rest)
        created.append(clean_arm)

        clean_meshes = []
        for obj, name in zip(mesh_objects, mesh_names):
            clean = _copy_mesh(scene, export_scene, arm_obj, clean_arm, obj, name, to_cm)
            clean_meshes.append(clean)
            created.append(clean)

        if write_mesh:
            file_name = mesh_file_name(mesh_name)
            export_scene.frame_start = export_scene.frame_end = 0
            _write_fbx(export_scene, os.path.join(out_dir, file_name), with_mesh=True, with_animation=False)
            stats = _mesh_stats(clean_meshes)
            stats["file"] = file_name
            manifest["mesh"] = stats
            log("Wrote %s: %d bones, %d triangles, %.2f cm tall"
                % (file_name, len(table), stats["triangles"], stats["height_cm"]))

        used_files = set()
        for action, channelbag, (start, end) in clips:
            file_name = animation_file_name(action.name)
            if file_name in used_files:
                raise ExportError("Two actions would be written to the same file %s." % file_name)
            used_files.add(file_name)
            baked, samples = _bake_action(scene, export_scene, arm_obj, anim_obj, clean_arm, table, action,
                                          channelbag, (start, end), to_cm)
            make_scene_active(export_scene)
            assign_action(clean_arm, baked, baked.slots[0])
            export_scene.frame_start, export_scene.frame_end = 0, end - start
            export_scene.frame_set(0)
            export_scene.name = os.path.splitext(file_name)[0][:60]   # becomes the take name in the file
            _write_fbx(export_scene, os.path.join(out_dir, file_name), with_mesh=False, with_animation=True)
            assign_action(clean_arm, None)
            bpy.data.actions.remove(baked)

            root_name = rules.ROOT_BONE if rules.ROOT_BONE in samples[start] else names[0]
            root_start = samples[start][root_name].translation
            root_end = samples[end][root_name].translation
            middle = (start + end) // 2
            manifest["animations"].append({
                "file": file_name,
                "action": action.name,
                "take": export_scene.name,
                "frame_start": start,
                "frame_end": end,
                "frame_count": end - start + 1,
                "file_frame_start": 0,
                "file_frame_end": end - start,
                "duration_s": round((end - start) / fps, 6),
                "root_bone": root_name,
                "root_start_cm": [round(v, 4) for v in root_start],
                "root_end_cm": [round(v, 4) for v in root_end],
                "root_travel_cm": round((root_end - root_start).length, 4),
                "sample_heads_cm": {str(frame): _positions(samples[frame], names) for frame in (start, middle, end)},
            })
            log("Wrote %s: frames %d to %d (%.3f s), root travels %.2f cm"
                % (file_name, start, end, (end - start) / fps, (root_end - root_start).length))
    finally:
        make_scene_active(scene)
        for obj in created:
            data = obj.data
            bpy.data.objects.remove(obj)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Armature):
                    bpy.data.armatures.remove(data)
                elif isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
        if export_scene is not None:
            bpy.data.scenes.remove(export_scene)
        temp_names.restore()
        # Put the action, the frame and the pose back as the animator left them.
        for state in saved_poses:
            if state.had_animation_data or state.obj.animation_data is not None:
                assign_action(state.obj, state.action, state.slot)
        scene.frame_set(saved_frame)
        for state in saved_poses:
            state.restore()
        bpy.context.view_layer.update()

    manifest_path = os.path.join(out_dir, rules.MANIFEST_NAME)
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1, sort_keys=False)
        handle.write("\n")
    log("Wrote %s" % rules.MANIFEST_NAME)
    return manifest
