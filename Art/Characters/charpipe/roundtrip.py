"""The round-trip check: read the exported FBX files back and compare them
with what the export tool measured in the source rig (export_manifest.json).

Two independent readers are used:

1. charpipe.fbx_reader, a small reader of the FBX file format that shares no
   code with Blender. It answers "what is literally in the file": units,
   node names and types, scales, bone list, skin weights, key counts, times.
2. Blender's own FBX importer, into an empty scene. It answers "what does a
   real importer make of the file": rest positions, animated positions at
   the first, middle and last frame, and bone directions.

Neither is Unreal Engine. What this check cannot prove is listed in
docs/art/rig-export-pipeline.md.

Use from Python:

    from charpipe import roundtrip
    rows = roundtrip.run("Art/Export/Characters/TestMannequin", test_mannequin=True)
    print(roundtrip.format_table(rows))

Importing a file with Blender empties the current scene, so run this in its
own process (Art/Characters/roundtrip_check.py does).
"""

from __future__ import annotations

import json
import math
import os

from . import rules
from .fbx_reader import FbxScene

POSITION_TOLERANCE_CM = 0.02      # positions read back from a file, per axis length
DIRECTION_TOLERANCE_DEG = 0.5     # bone directions in the limb sweep
SCALE_TOLERANCE = 1e-5


class Row:
    """One line of the pass/fail table."""

    __slots__ = ("file", "check", "expected", "found", "passed")

    def __init__(self, file, check, expected, found, passed):
        self.file = file
        self.check = check
        self.expected = str(expected)
        self.found = str(found)
        self.passed = bool(passed)


def _fmt(value, digits=3):
    if isinstance(value, float):
        text = ("%." + str(digits) + "f") % value
        text = text.rstrip("0").rstrip(".") if "." in text else text
        return "0" if text in ("-0", "") else text
    return str(value)


# ---------------------------------------------------------------------------
# Reader 1: the file itself
# ---------------------------------------------------------------------------

def _rotate_xyz_degrees(vector, degrees):
    """Apply an FBX Euler rotation (order XYZ) to a vector."""
    x, y, z = vector
    rx, ry, rz = (math.radians(v) for v in degrees)
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return x, y, z


def check_file(path, manifest, entry, is_mesh):
    """Checks on the raw FBX file. Returns a list of Row."""
    name = os.path.basename(path)
    rows = []

    def add(check, expected, found, passed):
        rows.append(Row(name, check, expected, found, passed))

    fbx = FbxScene.load(path)
    add("File unit (centimetres per unit)", "1", _fmt(fbx.unit_scale_factor), abs(fbx.unit_scale_factor - 1.0) < 1e-9)
    add("Written by (Unreal looks for 'Blender' to drop the Armature node)", "starts with 'Blender'",
        fbx.creator.split(" - ")[0], fbx.creator.startswith("Blender"))
    add("Frame rate in the file", _fmt(float(manifest["frame_rate"])), _fmt(fbx.frame_rate),
        abs(fbx.frame_rate - manifest["frame_rate"]) < 1e-6)

    tops = fbx.top_level_models()
    nulls = [m for m in tops if m.subtype == "Null"]
    add("Top-level skeleton node", "one Null named '%s'" % rules.ARMATURE_NAME,
        ", ".join("%s '%s'" % (m.subtype, m.name) for m in tops if m.subtype != "Mesh") or "none",
        len(nulls) == 1 and nulls[0].name == rules.ARMATURE_NAME)

    bones = fbx.bones()
    expected_names = [bone["name"] for bone in manifest["bones"]]
    found_names = [bone.name for bone in bones]
    add("Bone count = deform bones in Blender", len(expected_names), len(found_names),
        len(found_names) == len(expected_names))
    extra = sorted(set(found_names) - set(expected_names))
    missing = sorted(set(expected_names) - set(found_names))
    add("Bone names (no leaf bones, none missing)", "same %d names" % len(expected_names),
        "same names" if not extra and not missing else "extra: %s; missing: %s" % (extra or "none", missing or "none"),
        not extra and not missing)

    expected_parent = {bone["name"]: bone["parent"] for bone in manifest["bones"]}
    wrong = []
    for bone in bones:
        parent = fbx.parent_model(bone)
        parent_name = parent.name if parent is not None else None
        want = expected_parent.get(bone.name)
        if want is None:
            want = rules.ARMATURE_NAME
        if parent_name != want:
            wrong.append("%s under %s" % (bone.name, parent_name))
    add("Bone hierarchy (root under Armature, every parent as in Blender)", "as in Blender",
        "as in Blender" if not wrong else "; ".join(wrong[:4]), not wrong)

    worst_scale, worst_name = 0.0, ""
    for model in fbx.models:
        scale = model.vector("Lcl Scaling", (1.0, 1.0, 1.0))
        deviation = max(abs(v - 1.0) for v in scale)
        if deviation >= worst_scale:
            worst_scale, worst_name = deviation, model.name
    root = fbx.model(rules.ROOT_BONE)
    root_scale = root.vector("Lcl Scaling", (1.0, 1.0, 1.0)) if root is not None else None
    add("Root bone scale", "1, 1, 1", "no root bone" if root_scale is None else ", ".join(_fmt(v, 6) for v in root_scale),
        root_scale is not None and all(abs(v - 1.0) < SCALE_TOLERANCE for v in root_scale))
    add("Scale of every node (Armature, mesh, all bones)", "1 everywhere",
        "1 everywhere" if worst_scale < SCALE_TOLERANCE else "'%s' is off by %g" % (worst_name, worst_scale),
        worst_scale < SCALE_TOLERANCE)

    meshes = fbx.meshes()
    stacks = fbx.anim_stacks()
    curves = fbx.of_kind("AnimationCurve")
    if is_mesh:
        info = manifest["mesh"]
        add("Mesh nodes in the mesh file", len(info["objects"]), len(meshes), len(meshes) == len(info["objects"]))
        add("Animation in the mesh file", "none", "%d curve(s)" % len(curves) if curves else "none", not curves)
        low, high = math.inf, -math.inf
        triangles = 0
        non_triangles = 0
        unweighted = 0
        worst_sum = 0.0
        most = 0
        cluster_bones_ok = True
        for model, geom in meshes:
            rotation = model.vector("Lcl Rotation", (0.0, 0.0, 0.0))
            scale = model.vector("Lcl Scaling", (1.0, 1.0, 1.0))
            offset = model.vector("Lcl Translation", (0.0, 0.0, 0.0))
            vertices = fbx.geometry_vertices(geom)
            for vertex in vertices:
                scaled = tuple(vertex[i] * scale[i] for i in range(3))
                up = _rotate_xyz_degrees(scaled, rotation)[1] + offset[1]     # the file's up axis is +Y
                low, high = min(low, up), max(high, up)
            sizes = fbx.geometry_polygon_sizes(geom)
            triangles += sum(1 for size in sizes if size == 3)
            non_triangles += sum(1 for size in sizes if size != 3)
            sums = [0.0] * len(vertices)
            counts = [0] * len(vertices)
            for bone, indices, weights in fbx.skin_clusters(geom):
                if bone is None or bone.subtype != "LimbNode":
                    cluster_bones_ok = False
                for index, weight in zip(indices, weights):
                    if weight > rules.WEIGHT_EPSILON:
                        sums[index] += weight
                        counts[index] += 1
            unweighted += sum(1 for count in counts if count == 0)
            if sums:
                worst_sum = max(worst_sum, max(abs(total - 1.0) for total, count in zip(sums, counts) if count))
                most = max(most, max(counts))
        height_units = high - low if high > low else 0.0
        height_cm = height_units * fbx.unit_scale_factor
        add("Up axis of the file", "+Y", fbx.up_axis, fbx.up_axis == "+Y")
        add("Character height in file units", _fmt(info["height_cm"]), _fmt(height_units),
            abs(height_units - info["height_cm"]) < POSITION_TOLERANCE_CM)
        add("Character height in centimetres (file units x file unit)", _fmt(info["height_cm"]), _fmt(height_cm),
            abs(height_cm - info["height_cm"]) < POSITION_TOLERANCE_CM)
        add("Lowest point of the mesh (feet on the ground plane)", _fmt(info["bounds_min_cm"][2]), _fmt(low),
            abs(low - info["bounds_min_cm"][2]) < POSITION_TOLERANCE_CM)
        add("Triangles (everything triangulated)", "%d, no other polygons" % info["triangles"],
            "%d, %d other polygons" % (triangles, non_triangles),
            triangles == info["triangles"] and non_triangles == 0)
        add("Skin: every cluster belongs to a bone", "yes", "yes" if cluster_bones_ok else "no", cluster_bones_ok)
        add("Skin: vertices without weights", 0, unweighted, unweighted == 0)
        add("Skin: weights of each vertex add up to 1", "off by < 0.001", "off by %s at most" % _fmt(worst_sum, 6),
            worst_sum < 1e-3)
        add("Skin: most bones on one vertex", "<= %d" % rules.MAX_INFLUENCES, most, most <= rules.MAX_INFLUENCES)
    else:
        fps = float(manifest["frame_rate"])
        add("Mesh in the animation file", "none", len(meshes) or "none", not meshes)
        add("Takes (actions) in the file", "1, named '%s'" % entry["take"],
            ", ".join("'%s'" % stack[0] for stack in stacks) or "none",
            len(stacks) == 1 and stacks[0][0] == entry["take"])
        if stacks:
            _name, start, stop, _stack = stacks[0]
            add("Take start", "0 s", "%s s" % _fmt(start, 5), abs(start) < 1e-9)
            add("Take length", "%s s = %d frames at %s fps" % (_fmt(entry["duration_s"], 4),
                                                              entry["frame_end"] - entry["frame_start"], _fmt(fps)),
                "%s s = %s frames" % (_fmt(stop - start, 4), _fmt((stop - start) * fps, 3)),
                abs((stop - start) - entry["duration_s"]) < 1e-6)
        if root is not None:
            translation = fbx.curves(root, "Lcl Translation")
            counts = sorted({len(times) for times, _values in translation.values()})
            add("Keys on the root bone (one per frame, no key removed)", entry["frame_count"],
                "/".join(str(c) for c in counts) or "none", counts == [entry["frame_count"]])
            if len(translation) == 3 and all(len(translation[axis][0]) > 1 for axis in "XYZ"):
                times = translation["X"][0]
                add("First key of the root bone (the file's clock starts at 0)", "0 s", "%s s" % _fmt(times[0], 5),
                    abs(times[0]) < 1e-9)
                step = max(abs((times[i + 1] - times[i]) - 1.0 / fps) for i in range(len(times) - 1))
                add("Key spacing", "1/%s s" % _fmt(fps), "1/%s s, worst error %.2e s" % (_fmt(fps), step), step < 1e-6)
                delta = [translation[axis][1][-1] - translation[axis][1][0] for axis in "XYZ"]
                travel = math.sqrt(sum(v * v for v in delta))
                add("Root bone travel in file units", _fmt(entry["root_travel_cm"]), _fmt(travel),
                    abs(travel - entry["root_travel_cm"]) < POSITION_TOLERANCE_CM)
            else:
                add("Root bone travel in file units", _fmt(entry["root_travel_cm"]), "no location keys on the root",
                    False)
        else:
            add("Root bone travel in file units", _fmt(entry["root_travel_cm"]), "no root bone", False)
        # No bone may be scaled at any key.
        worst = 0.0
        for bone in bones:
            for _axis, (_times, values) in fbx.curves(bone, "Lcl Scaling").items():
                if values:
                    worst = max(worst, max(abs(v - 1.0) for v in values))
        add("Bone scale keys", "all exactly 1", "largest deviation %s" % _fmt(worst, 6), worst < SCALE_TOLERANCE)
        armature = nulls[0] if len(nulls) == 1 else None
        moving = 0
        if armature is not None:
            for prop in ("Lcl Translation", "Lcl Rotation", "Lcl Scaling"):
                for _axis, (_times, values) in fbx.curves(armature, prop).items():
                    if values and max(values) - min(values) > 1e-6:
                        moving += 1
        add("Animation on the Armature node itself", "none", "%d moving channel(s)" % moving if moving else "none",
            moving == 0)
    return rows


# ---------------------------------------------------------------------------
# Reader 2: Blender's importer
# ---------------------------------------------------------------------------

def _import_into_empty_scene(path):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=path, anim_offset=0.0)
    armatures = [obj for obj in bpy.data.objects if obj.type == 'ARMATURE']
    meshes = [obj for obj in bpy.data.objects if obj.type == 'MESH']
    return bpy.context.scene, armatures, meshes


def _world_heads_cm(arm_obj):
    """World positions of all bone heads in centimetres, as currently evaluated."""
    import bpy
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = arm_obj.evaluated_get(depsgraph)
    world = evaluated.matrix_world
    return {pb.name: (world @ pb.head) * rules.CM_PER_METRE for pb in evaluated.pose.bones}


def _worst_position_error(found, expected):
    worst, worst_name = 0.0, ""
    for name, position in expected.items():
        if name not in found:
            return math.inf, name
        error = math.sqrt(sum((found[name][i] - position[i]) ** 2 for i in range(3)))
        if error >= worst:
            worst, worst_name = error, name
    return worst, worst_name


def check_import(path, manifest, entry, is_mesh, test_mannequin=False):
    """Checks after importing the file with Blender. Returns a list of Row."""
    import bpy
    name = os.path.basename(path)
    rows = []

    def add(check, expected, found, passed):
        rows.append(Row(name, "Re-import: " + check, expected, found, passed))

    scene, armatures, meshes = _import_into_empty_scene(path)
    add("armature objects", 1, len(armatures), len(armatures) == 1)
    if len(armatures) != 1:
        return rows
    arm_obj = armatures[0]
    expected_names = [bone["name"] for bone in manifest["bones"]]
    found_names = [bone.name for bone in arm_obj.data.bones]
    add("bone count", len(expected_names), len(found_names), sorted(found_names) == sorted(expected_names))
    tops = [bone.name for bone in arm_obj.data.bones if bone.parent is None]
    add("top bone", rules.ROOT_BONE, ", ".join(tops), tops == [rules.ROOT_BONE])

    if is_mesh:
        info = manifest["mesh"]
        arm_obj.data.pose_position = 'REST'
        bpy.context.view_layer.update()
        heads = _world_heads_cm(arm_obj)
        worst, worst_name = _worst_position_error(heads, manifest["rest_heads_cm"])
        add("rest position of every bone", "within %s cm of Blender source" % _fmt(POSITION_TOLERANCE_CM),
            "worst %s cm (%s)" % (_fmt(worst, 4), worst_name), worst < POSITION_TOLERANCE_CM)
        low, high = math.inf, -math.inf
        for obj in meshes:
            for vertex in obj.data.vertices:
                z = (obj.matrix_world @ vertex.co).z * rules.CM_PER_METRE
                low, high = min(low, z), max(high, z)
        height = high - low if high > low else 0.0
        add("character height", "%s cm" % _fmt(info["height_cm"]), "%s cm" % _fmt(height),
            abs(height - info["height_cm"]) < POSITION_TOLERANCE_CM)
        if test_mannequin:
            add("test mannequin is 180 cm tall", "180 cm", "%s cm" % _fmt(height), abs(height - 180.0) < POSITION_TOLERANCE_CM)
        return rows

    anim = arm_obj.animation_data
    action = anim.action if anim else None
    add("action on the armature", "1", "1" if action else "none", action is not None)
    if action is None:
        return rows
    length = entry["frame_end"] - entry["frame_start"]
    frame_range = tuple(action.frame_range)
    add("frame range (the file starts its clock at 0)", "0 to %d" % length,
        "%s to %s" % (_fmt(frame_range[0]), _fmt(frame_range[1])),
        abs(frame_range[0]) < 1e-4 and abs(frame_range[1] - length) < 1e-4)
    add("scene frame rate after import", _fmt(float(manifest["frame_rate"])),
        _fmt(scene.render.fps / scene.render.fps_base),
        abs(scene.render.fps / scene.render.fps_base - manifest["frame_rate"]) < 1e-6)

    worst, worst_at = 0.0, ""
    for frame_text, expected in sorted(entry["sample_heads_cm"].items(), key=lambda item: int(item[0])):
        frame = int(frame_text)
        scene.frame_set(frame - entry["frame_start"])
        error, bone = _worst_position_error(_world_heads_cm(arm_obj), expected)
        if error >= worst:
            worst, worst_at = error, "%s at frame %d" % (bone, frame)
    add("every bone at the first, middle and last frame", "within %s cm of Blender source" % _fmt(POSITION_TOLERANCE_CM),
        "worst %s cm (%s)" % (_fmt(worst, 4), worst_at), worst < POSITION_TOLERANCE_CM)

    # The root's travel is measured over the frames the file really has.
    scene.frame_set(int(round(frame_range[0])))
    first = _world_heads_cm(arm_obj).get(entry["root_bone"])
    scene.frame_set(int(round(frame_range[1])))
    last = _world_heads_cm(arm_obj).get(entry["root_bone"])
    if first is None or last is None:
        add("root bone travel", "%s cm" % _fmt(entry["root_travel_cm"]), "no bone '%s'" % entry["root_bone"], False)
    else:
        delta = last - first
        add("root bone travel", "%s cm" % _fmt(entry["root_travel_cm"]), "%s cm" % _fmt(delta.length),
            abs(delta.length - entry["root_travel_cm"]) < POSITION_TOLERANCE_CM)
        if test_mannequin and entry["action"].endswith("RootMotion300"):
            add("root travels exactly 300 cm, straight ahead (Blender -Y, Unreal +Y)", "0, -300, 0",
                ", ".join(_fmt(v, 3) for v in delta),
                abs(delta.x) < POSITION_TOLERANCE_CM and abs(delta.y + 300.0) < POSITION_TOLERANCE_CM
                and abs(delta.z) < POSITION_TOLERANCE_CM)
            scene.frame_set((entry["frame_end"] - entry["frame_start"]) // 2)
            middle = _world_heads_cm(arm_obj)[entry["root_bone"]] - first
            add("root is half-way at the middle frame (constant speed)", "0, -150, 0",
                ", ".join(_fmt(v, 3) for v in middle),
                abs(middle.y + 150.0) < POSITION_TOLERANCE_CM and abs(middle.x) < POSITION_TOLERANCE_CM)

    if test_mannequin and entry["action"].endswith(("LimbSweep", "RootMotion300")):
        scene.frame_set(0)
        error, bone = _worst_position_error(_world_heads_cm(arm_obj), manifest["rest_heads_cm"])
        add("first frame is the rest pose (nothing left over from another clip)",
            "within %s cm of the rest pose" % _fmt(POSITION_TOLERANCE_CM), "worst %s cm (%s)" % (_fmt(error, 4), bone),
            error < POSITION_TOLERANCE_CM)

    if test_mannequin and entry["action"].endswith("LimbSweep"):
        from . import mannequin
        axis_index = {"X": 0, "Y": 1, "Z": 2}
        worst_angle, worst_at, beats = 0.0, "", 0
        for label, peak, expectations in mannequin.sweep_expectations():
            scene.frame_set(peak - entry["frame_start"])
            depsgraph = bpy.context.evaluated_depsgraph_get()
            evaluated = arm_obj.evaluated_get(depsgraph)
            rotation = evaluated.matrix_world.to_3x3().normalized()
            beats += 1
            for bone, axis, direction in expectations:
                column = (rotation @ evaluated.pose.bones[bone].matrix.to_3x3().normalized()).col[axis_index[axis]]
                cosine = max(-1.0, min(1.0, column.normalized().dot(direction)))
                angle = math.degrees(math.acos(cosine))
                if angle >= worst_angle:
                    worst_angle, worst_at = angle, "%s %s at %s" % (bone, axis, label)
        add("limb sweep: bone directions at the peak of all %d beats" % beats,
            "within %s degrees of the authored angles" % _fmt(DIRECTION_TOLERANCE_DEG),
            "worst %s degrees (%s)" % (_fmt(worst_angle, 4), worst_at), worst_angle < DIRECTION_TOLERANCE_DEG)
    return rows


# ---------------------------------------------------------------------------
# Running and reporting
# ---------------------------------------------------------------------------

def load_manifest(folder):
    with open(os.path.join(folder, rules.MANIFEST_NAME), "r", encoding="utf-8") as handle:
        return json.load(handle)


def run(folder, test_mannequin=False, use_blender=True):
    """Check every FBX the manifest of `folder` lists. Returns a list of Row."""
    manifest = load_manifest(folder)
    jobs = []
    if manifest.get("mesh"):
        jobs.append((manifest["mesh"]["file"], manifest["mesh"], True))
    for entry in manifest.get("animations", []):
        jobs.append((entry["file"], entry, False))
    rows = []
    for file_name, entry, is_mesh in jobs:
        path = os.path.join(folder, file_name)
        if not os.path.exists(path):
            rows.append(Row(file_name, "File exists", "yes", "missing", False))
            continue
        rows.extend(check_file(path, manifest, entry, is_mesh))
        if use_blender:
            rows.extend(check_import(path, manifest, entry, is_mesh, test_mannequin))
    if test_mannequin:
        rows.append(Row("(all)", "Test skeleton bone count", 23, manifest["deform_bone_count"],
                        manifest["deform_bone_count"] == 23))
    return rows


def all_passed(rows):
    return bool(rows) and all(row.passed for row in rows)


def format_table(rows):
    """The table as plain text for the terminal."""
    widths = [max(len(getattr(row, key)) for row in rows) for key in ("file", "check", "expected", "found")]
    widths = [max(w, len(h)) for w, h in zip(widths, ("File", "Check", "Expected", "Found"))]
    line = "%-4s  %-{0}s  %-{1}s  %-{2}s  %s".format(widths[0], widths[1], widths[2])
    out = [line % ("", "File", "Check", "Expected", "Found")]
    for row in rows:
        out.append(line % ("PASS" if row.passed else "FAIL", row.file, row.check, row.expected, row.found))
    failed = sum(1 for row in rows if not row.passed)
    out.append("")
    out.append("%d checks, %d passed, %d failed" % (len(rows), len(rows) - failed, failed))
    return "\n".join(out)


def format_markdown(rows):
    """The table as Markdown for the documentation."""
    out = ["| Result | File | Check | Expected | Found |", "| --- | --- | --- | --- | --- |"]
    for row in rows:
        out.append("| %s | `%s` | %s | %s | %s |" % ("pass" if row.passed else "**FAIL**", row.file, row.check,
                                                   row.expected.replace("|", "/"), row.found.replace("|", "/")))
    failed = sum(1 for row in rows if not row.passed)
    out.append("")
    out.append("%d checks, %d passed, %d failed." % (len(rows), len(rows) - failed, failed))
    return "\n".join(out)
