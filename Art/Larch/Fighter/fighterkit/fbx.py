"""Writes the FBX files with this repository's own exporter (Art/Characters/charpipe) and checks them with it.

The exporter writes into a staging folder under Art/Source; the files are then copied to the
folders the asset contract asks for, and the exporter's own record stays in staging, where
the round-trip check needs it.
"""

import json
import os
import shutil
import sys

import bpy
import numpy as np
from mathutils import Matrix

from . import paths, rig as rigging, studio
from .animate import FPS

if paths.CHARACTERS not in sys.path:
    sys.path.insert(0, paths.CHARACTERS)

from charpipe import export as char_export, roundtrip, rules, validation  # noqa: E402
from charpipe.scene_utils import new_action_for_object  # noqa: E402

STAGE = os.path.join(paths.SOURCE, "export")


def make_action(armature, rig, name, poses):
    """poses: list of (bones,4,4) armature-space matrices, one per frame."""
    action, bag = new_action_for_object(name, armature)
    poses = np.asarray(poses)
    frames = len(poses)
    local = np.empty_like(poses)
    for i, parent in enumerate(rig.parent_index):
        if parent < 0:
            local[:, i] = poses[:, i]
        else:
            local[:, i] = np.linalg.inv(poses[:, parent]) @ poses[:, i]
    basis = np.linalg.inv(rig.local_rest)[None] @ local
    co = np.zeros(frames * 2)
    co[0::2] = np.arange(frames)
    for i, bone in enumerate(rig.names):
        quats, previous = [], None
        for f in range(frames):
            quat = Matrix(basis[f, i, :3, :3].tolist()).to_quaternion()
            if previous is not None and previous.dot(quat) < 0:
                quat.negate()
            previous = quat
            quats.append(tuple(quat))
        quats = np.array(quats)
        places = basis[:, i, :3, 3]
        curves = [("rotation_quaternion", k, quats[:, k]) for k in range(4)]
        if np.abs(places).max() > 1e-7:
            curves += [("location", k, places[:, k]) for k in range(3)]
        for prop, index, values in curves:
            curve = bag.fcurves.new('pose.bones["%s"].%s' % (bone, prop), index=index, group_name=bone)
            curve.keyframe_points.add(frames)
            co[1::2] = values
            curve.keyframe_points.foreach_set("co", co)
            curve.keyframe_points.foreach_set("interpolation", np.ones(frames, dtype=np.int32))      # linear
            curve.update()
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, frames - 1
    action.use_fake_user = True
    return action


def export_animations(rig, clips, poses_of, log=print):
    """clips: list of Clip; poses_of(clip) -> list of pose matrices. Returns the exporter's record."""
    scene = studio.reset(FPS)
    armature = rigging.make_armature(rig)
    names = []
    for clip in clips:
        name = "A_Fighter_" + clip.name
        make_action(armature, rig, name, poses_of(clip))
        names.append(name)
    out = os.path.join(STAGE, "Anims")
    shutil.rmtree(out, ignore_errors=True)
    record = char_export.export_character(scene, armature, out, action_names=names, write_mesh=False,
                                          source_label="Art/Larch/Fighter", log=lambda *a: None)
    target = paths.ensure(os.path.join(paths.EXPORT, "Anims"))
    for old in os.listdir(target):
        if old.endswith(".fbx") and old[:-4] not in names:
            os.remove(os.path.join(target, old))
    for entry in record["animations"]:
        shutil.copy2(os.path.join(out, entry["file"]), os.path.join(target, entry["file"]))
    log("wrote %d animation files" % len(record["animations"]))
    return record


def export_mesh(scene, armature, obj, log=print):
    """Checks and exports one skinned mesh object. Its name is the asset's name."""
    options = validation.Options(fps=FPS, max_influences=4, check_meshes=True, check_actions=False, mesh_objects=[obj])
    report = validation.validate(scene, armature, options)
    if report.errors:
        raise RuntimeError(report.format())
    out = os.path.join(STAGE, obj.name)
    shutil.rmtree(out, ignore_errors=True)
    record = char_export.export_character(scene, armature, out, mesh_objects=[obj], write_animations=False,
                                          mesh_name=obj.name, source_label="Art/Larch/Fighter", log=lambda *a: None)
    target = paths.ensure(os.path.join(paths.EXPORT, "Meshes"))
    shutil.copy2(os.path.join(out, record["mesh"]["file"]), os.path.join(target, record["mesh"]["file"]))
    log("wrote %s: %d triangles, %d bones, %.1f cm" % (record["mesh"]["file"], record["mesh"]["triangles"],
                                                       record["deform_bone_count"], record["mesh"]["height_cm"]))
    return record


def check(folders=None, log=print):
    """The repository's round-trip check over every staging folder. Empties the open scene. Returns (total, failed rows)."""
    total, failed = 0, []
    for name in folders or sorted(os.listdir(STAGE)):
        folder = os.path.join(STAGE, name)
        if os.path.exists(os.path.join(folder, rules.MANIFEST_NAME)):
            rows = roundtrip.run(folder)
            total += len(rows)
            failed += [r for r in rows if not r.passed]
            log("round trip %s: %d checks, %d failed" % (name, len(rows), sum(1 for r in rows if not r.passed)))
    return total, failed


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data):
    paths.ensure(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
        handle.write("\n")
