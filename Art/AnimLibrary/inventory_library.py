"""Take inventory of downloaded animation-library files (glTF/GLB, FBX, .blend).

What it makes: five CSV files that describe what is really inside the files,
so nobody has to trust a store page:
    <prefix>_files.csv      one row per file: size, sha256, format facts
    <prefix>_skeletons.csv  one row per skeleton: bone count, root bone,
                            scale, height, facing, round-trip warnings
    <prefix>_bones.csv      one row per bone: parent, depth, position
    <prefix>_clips.csv      one row per animation clip: frames, frame rate,
                            whether the root bone or only the hips travel
    <prefix>_meshes.csv     one row per mesh: triangle count, skinning facts

How to run (either form), from any folder:
    blender --background --python inventory_library.py -- [options]
    <python with bpy> inventory_library.py -- [options]

Options:
    --input PATH      file, folder or .zip to read; repeat for several.
                      Default: Art/ThirdParty/_cache/quaternius
    --out-dir PATH    where the CSV files go. Default: this folder.
    --prefix NAME     start of the CSV file names. Default: inventory
    --unpack-dir PATH where .zip archives are unpacked. Default: next to
                      each archive, in a folder named <archive>_unpacked.
    --ue-source PATH  optional path to IKRigAutoCharacterizer.cpp from the
                      team's Unreal Engine install; adds a score for how
                      well each skeleton matches Epic's mannequin and other
                      skeletons the IK Retargeter recognises on its own.
    --max-samples N   poses sampled per clip for the travel check (default 48)

Nothing is converted or exported; files are only read. Re-running overwrites
the CSV files. Downloaded .blend files are opened with Python scripts off.
"""

import argparse
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animlib_common as common  # noqa: E402

FILES_HEADER = [
    "file", "archive", "format", "bytes", "sha256", "loaded_with", "written_by",
    "fbx_version", "fbx_unit_scale_factor", "file_fps", "file_fps_basis", "fbx_up_axis",
    "fbx_front_axis", "nodes_above_root_joint", "animations_in_header",
    "skeletons", "meshes", "clips", "triangles_total", "notes",
]
SKELETONS_HEADER = [
    "file", "armature_object", "bone_count", "deform_bones", "non_deform_bones",
    "root_bone_count", "root_bones", "root_head_x_m", "root_head_y_m", "root_head_z_m",
    "root_at_origin", "hips_bone", "hips_height_m", "max_depth", "deepest_chain",
    "object_scale", "object_rotation_deg", "object_location_m",
    "rest_height_m", "rest_lowest_z_m", "rest_width_x_m", "rest_depth_y_m",
    "height_in_unreal_units_at_100_per_m", "facing_in_blender", "naming_style",
    "names_unreal_would_change", "helper_bones", "unreal_auto_template",
    "ue5_mannequin_match", "ue5_mannequin_missing", "other_template_matches", "warnings",
]
BONES_HEADER = [
    "file", "armature_object", "index", "bone", "parent", "depth", "deform", "children",
    "head_x_m", "head_y_m", "head_z_m", "length_m", "name_in_unreal", "name_changes_in_unreal",
]
CLIPS_HEADER = [
    "file", "armature_object", "clip", "action_name", "frame_start", "frame_end", "frames",
    "scene_fps", "duration_s", "file_fps", "file_fps_basis", "key_step_frames",
    "keys_on_whole_frames", "animated_bones", "object_level_curves",
    "root_bone", "root_net_x_m", "root_net_y_m", "root_net_z_m", "root_path_m", "root_max_from_start_m",
    "hips_net_x_m", "hips_net_y_m", "hips_net_z_m", "hips_path_m", "hips_max_horizontal_m",
    "travel", "first_and_last_pose_match", "name_hints", "header_duration_s", "matches_header",
]
MESHES_HEADER = [
    "file", "mesh_object", "armature_object", "vertices", "faces", "triangles", "materials",
    "uv_layers", "vertex_groups", "max_bones_per_vertex", "shape_keys",
    "size_x_m", "size_y_m", "size_z_m",
]

TRAVEL_IN_PLACE = "in place"
TRAVEL_ROOT = "root motion (the root bone travels)"
TRAVEL_HIPS = "travels without root motion (hips move, root bone does not)"
TRAVEL_OBJECT = "travels on the armature object (not on a bone)"


def _vec(values, digits=4):
    return " ".join(common.fmt(float(v), digits) for v in values)


def _naming_style(names):
    styles = []
    lowered = [n.lower() for n in names]
    if sum(1 for n in names if n.endswith(("_l", "_r"))) >= 4:
        styles.append("lower-case _l/_r (Epic style)")
    if sum(1 for n in names if n.endswith((".L", ".R"))) >= 4:
        styles.append(".L/.R (Blender style)")
    if sum(1 for n in names if n.endswith(("_L", "_R"))) >= 4:
        styles.append("_L/_R")
    if sum(1 for n in lowered if "left" in n or "right" in n) >= 4:
        styles.append("Left/Right words")
    if any(n.startswith("mixamorig") for n in lowered):
        styles.append("mixamorig prefix")
    if any(n.startswith("DEF-") for n in names):
        styles.append("Rigify DEF- bones")
    return "; ".join(styles) if styles else "other"


def _helper_bones(names):
    helpers = [n for n in names if n.startswith(("ORG-", "MCH-", "WGT-")) or n.lower().endswith(("_end", ".end", "_nub"))]
    return helpers


def _deepest_chain(bones):
    by_name = {b["name"]: b for b in bones}
    deepest = max(bones, key=lambda b: (b["depth"], b["name"]))
    chain, cursor = [], deepest
    while cursor is not None:
        chain.append(cursor["name"])
        cursor = by_name.get(cursor["parent"]) if cursor["parent"] else None
    return " > ".join(reversed(chain))


def _clip_name(action_name, object_names):
    parts = [p for p in action_name.split("|") if p]
    kept = [p for p in parts if p not in object_names and p.lower() not in ("baselayer", "base layer", "layer0")]
    return "|".join(kept) if kept else action_name


def _name_hints(clip):
    words = common.tokens(clip)
    hints = []
    for word, label in (("rm", "RM in name"), ("rootmotion", "RM in name"), ("loop", "loop in name"),
                        ("inplace", "in-place in name"), ("ip", "in-place in name"),
                        ("start", "start"), ("enter", "enter"), ("exit", "exit"), ("end", "end"),
                        ("land", "land"), ("additive", "additive in name")):
        if word in words and label not in hints:
            hints.append(label)
    return "; ".join(hints)


def _fbx_root_warnings(facts):
    """What the nodes above the first joint mean for an Unreal import.

    Read from the Unreal Engine 5.9.0 importer source (Interchange FBX parser,
    FFbxParser::GetSkeletonNode): a node above the root joint is turned into
    an extra root bone, except one node named "armature" directly under the
    scene root in a file whose creator text starts with "Blender". That node
    is left out, but its scale is not: a scale other than 1 on it is the
    usual cause of a root bone with scale 100 or 0.01. Confirm in the editor.
    """
    chain = facts.get("above_root_joint") or []
    if not chain:
        return []
    warnings = []
    by_blender = str(facts.get("creator", "")).startswith("Blender")
    dropped = by_blender and len(chain) == 1 and chain[0]["name"].lower() == "armature"
    if dropped:
        scale = chain[0]["scaling"]
        if max(abs(v - 1.0) for v in scale) > 1e-4:
            warnings.append(
                f"FBX: the Armature node above the root joint has scale {_vec(scale, 3)}; "
                "Unreal leaves this node out, and a scaled one is the usual cause of a wrongly scaled root bone")
    else:
        names = ", ".join(f"'{n['name']}' ({n['type']})" for n in chain)
        warnings.append(f"FBX: node above the root joint that Unreal would import as an extra root bone: {names}")
    unit = facts.get("unit_scale_factor")
    if unit is not None and abs(unit - 1.0) > 1e-6 and abs(unit - 100.0) > 1e-6:
        warnings.append(f"FBX unit scale factor is {common.fmt(unit)} (1 = centimetres, 100 = metres)")
    return warnings


def _sample_frames(start, end, limit):
    first, last = int(math.floor(start)), int(math.ceil(end))
    count = last - first + 1
    if count <= 1:
        return [float(first)]
    if count <= limit:
        return [float(f) for f in range(first, last + 1)]
    return [first + (last - first) * i / (limit - 1) for i in range(limit)]


def _travel(scene, armature, root_name, hips_name, start, end, limit):
    """Sample the clip and measure how far the root bone and the hips go."""
    import bpy

    samples = _sample_frames(start, end, limit)
    root_points, hips_points, object_points, poses = [], [], [], []
    for frame in samples:
        whole = int(math.floor(frame))
        scene.frame_set(whole, subframe=frame - whole)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = armature.evaluated_get(graph)
        world = evaluated.matrix_world
        object_points.append(world.translation.copy())
        if root_name:
            root_points.append((world @ evaluated.pose.bones[root_name].matrix).translation.copy())
        if hips_name:
            hips_points.append((world @ evaluated.pose.bones[hips_name].matrix).translation.copy())
        if frame in (samples[0], samples[-1]):
            poses.append({pb.name: pb.matrix_basis.copy() for pb in evaluated.pose.bones})

    def measure(points):
        if not points:
            return None
        net = points[-1] - points[0]
        path = sum((b - a).length for a, b in zip(points, points[1:]))
        far = max((p - points[0]).length for p in points)
        far_flat = max(math.hypot(p.x - points[0].x, p.y - points[0].y) for p in points)
        return {"net": net, "path": path, "max": far, "max_flat": far_flat,
                "net_flat": math.hypot(net.x, net.y)}

    result = {"root": measure(root_points), "hips": measure(hips_points), "object": measure(object_points)}
    match = None
    if len(poses) == 2:
        worst_angle, worst_shift = 0.0, 0.0
        for name, first in poses[0].items():
            if name == root_name:
                continue
            last = poses[1][name]
            angle = first.to_quaternion().rotation_difference(last.to_quaternion()).angle
            worst_angle = max(worst_angle, math.degrees(angle))
            worst_shift = max(worst_shift, (first.translation - last.translation).length)
        match = worst_angle < 2.0 and worst_shift < 0.02
    result["first_last_match"] = match
    return result


def _classify(travel, object_curves):
    root, hips, obj = travel["root"], travel["hips"], travel["object"]
    if object_curves and obj and obj["max"] > 0.05:
        return TRAVEL_OBJECT
    if root and root["max"] > 0.05:
        return TRAVEL_ROOT
    if hips and (hips["net_flat"] > 0.25 or hips["max_flat"] > 0.5):
        return TRAVEL_HIPS
    return TRAVEL_IN_PLACE


def inventory_file(asset, label_root, templates, max_samples):
    """Read one asset file. Returns dict of row lists for the five tables."""
    import bpy

    path = asset["path"]
    label = os.path.relpath(path, label_root).replace(os.sep, "/") if common.is_inside(path, label_root) else os.path.basename(path)
    archive = os.path.basename(asset["archive"]) if asset["archive"] else ""
    ext = os.path.splitext(path)[1].lower()
    rows = {"files": [], "skeletons": [], "bones": [], "clips": [], "meshes": []}
    notes = []
    file_row = {
        "file": label, "archive": archive, "format": ext.lstrip("."),
        "bytes": os.path.getsize(path), "sha256": common.sha256_file(path),
    }

    header_clips, file_fps, fps_basis, fbx_warnings = {}, None, "not stored in the file", []
    if ext in (".glb", ".gltf"):
        try:
            facts = common.gltf_facts(path)
        except (ValueError, KeyError, OSError) as error:
            facts, _ = None, notes.append(f"glTF header not readable: {error}")
        if facts:
            file_row["written_by"] = facts["generator"]
            file_row["animations_in_header"] = len(facts["animations"])
            rates = [a["fps_estimate"] for a in facts["animations"] if a["fps_estimate"]]
            if rates:
                file_fps = max(set(rates), key=rates.count)
                fps_basis = "estimate: smallest step between keys (glTF stores no frame rate)"
                if len(set(rates)) > 1:
                    notes.append("clips imply different frame rates: " + ", ".join(common.fmt(r) for r in sorted(set(rates))))
            header_clips = {a["name"]: a["duration_s"] for a in facts["animations"]}
            if facts["scene_root_nodes"]:
                file_row["nodes_above_root_joint"] = "scene roots: " + ", ".join(facts["scene_root_nodes"])
    elif ext == ".fbx":
        facts = common.fbx_facts(path)
        if facts["error"]:
            notes.append(facts["error"])
        file_row["written_by"] = facts["creator"]
        file_row["fbx_version"] = facts["version"]
        file_row["fbx_unit_scale_factor"] = facts["unit_scale_factor"]
        file_row["fbx_up_axis"], file_row["fbx_front_axis"] = facts["up_axis"], facts["front_axis"]
        file_row["animations_in_header"] = len(facts["stacks"])
        if facts["declared_fps"]:
            file_fps, fps_basis = facts["declared_fps"], "FBX global settings"
        header_clips = {s["name"]: s["duration_s"] for s in facts["stacks"]}
        chain = facts["above_root_joint"]
        if chain:
            file_row["nodes_above_root_joint"] = "; ".join(
                f"{n['name']} ({n['type']}, scale {_vec(n['scaling'], 3)})" for n in chain)
        elif facts["root_joints"]:
            file_row["nodes_above_root_joint"] = "none"
        fbx_warnings.extend(_fbx_root_warnings(facts))
        if len(facts["root_joints"]) > 1:
            notes.append("more than one top joint in the FBX: " + ", ".join(facts["root_joints"]))
    file_row["file_fps"], file_row["file_fps_basis"] = file_fps, fps_basis

    scene_fps = int(round(file_fps)) if file_fps else 30
    scene = common.reset_scene(scene_fps)
    try:
        file_row["loaded_with"] = common.import_asset(path)
    except Exception as error:  # importers raise RuntimeError; keep going with other files
        notes.append(f"import failed: {str(error).strip().splitlines()[-1] if str(error).strip() else type(error).__name__}")
        file_row["notes"] = " | ".join(notes)
        rows["files"].append(file_row)
        return rows
    scene = bpy.context.scene
    if ext == ".blend":
        scene_fps = scene.render.fps / scene.render.fps_base
        file_row["file_fps"], file_row["file_fps_basis"] = scene_fps, "frame rate of the .blend scene"
        file_fps, fps_basis = scene_fps, file_row["file_fps_basis"]
    else:
        after = scene.render.fps / scene.render.fps_base
        if abs(after - scene_fps) > 1e-6:
            notes.append(f"the importer changed the scene frame rate to {common.fmt(after)}")
            scene_fps = after

    object_names = {o.name for o in bpy.data.objects}
    armatures = common.armature_objects()
    all_meshes = sorted((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: o.name)
    mesh_owner = {}
    triangles_total = 0

    for armature in armatures:
        bones = common.bone_rows(armature)
        names = [b["name"] for b in bones]
        parents = [b["parent"] for b in bones]
        roots = [b for b in bones if not b["parent"]]
        hips = common.find_hips(armature)
        meshes = common.skinned_meshes(armature)
        for mesh in meshes:
            mesh_owner[mesh.name] = armature.name
        bounds = common.world_bbox_at_rest(armature, meshes) if meshes else None
        main_root = None
        if roots:
            main_root = roots[0]
            if hips is not None:
                cursor = hips
                while cursor.parent is not None:
                    cursor = cursor.parent
                main_root = next((r for r in roots if r["name"] == cursor.name), roots[0])
        facing = common.facing_axis(armature)
        changed = [n for n in names if common.unreal_sanitize_bone_name(n) != n]
        helpers = _helper_bones(names)
        deform = sum(1 for b in bones if b["deform"])
        scale = tuple(armature.scale)
        rotation = tuple(math.degrees(a) for a in armature.matrix_world.to_euler('XYZ'))

        warnings = []
        if len(roots) != 1:
            warnings.append(f"{len(roots)} top-level bones: Unreal wants exactly one root bone")
        if main_root and max(abs(v) for v in main_root["head"]) > 1e-3:
            warnings.append("root bone is not at the origin")
        if main_root and main_root["name"].lower() != "root":
            warnings.append(f"top bone is called '{main_root['name']}', not 'root'")
        if main_root and hips is not None and main_root["name"] == hips.name:
            warnings.append("the hips are the top bone: there is no separate root bone for root motion")
        if max(abs(s - 1.0) for s in scale) > 1e-4:
            warnings.append(f"armature object scale is {_vec(scale, 4)} after import, not 1")
        if max(abs(r) for r in rotation) > 0.01:
            warnings.append(f"armature object is rotated {_vec(rotation, 2)} degrees after import")
        if len(bones) - deform:
            warnings.append(f"{len(bones) - deform} bones are not deform bones: export deform bones only")
        if helpers:
            warnings.append(f"{len(helpers)} helper or leaf bones (ORG-/MCH-/_end)")
        if changed:
            warnings.append(f"{len(changed)} bone names contain characters Unreal replaces with '_'")
        if facing and facing != "-Y":
            warnings.append(f"character faces {facing} in Blender; the project convention is -Y")
        if bounds and abs(bounds[0][2]) > 0.01:
            warnings.append(f"lowest point of the mesh is at Z = {common.fmt(bounds[0][2], 3)} m, not on the floor")
        warnings.extend(fbx_warnings)

        best_template, mannequin_found, mannequin_missing, others = "", "", "", []
        if templates:
            picked, results = common.pick_unreal_template(templates, names, parents)
            best_template = picked or "none"
            for template_name in sorted(results):
                result = results[template_name]
                summary = (f"{result['found']} of {result['template_bones']} template bones found, "
                           f"{result['skeleton_matching']} of {len(names)} skeleton bones match name and parent")
                if template_name == "UE5 Mannequin":
                    mannequin_found = summary
                    missing = result["missing"]
                    mannequin_missing = (", ".join(missing[:10]) + (f" ... ({len(missing)} in all)" if len(missing) > 10 else "")) if missing else "none"
                else:
                    others.append(f"{template_name}: {summary}")

        rows["skeletons"].append({
            "file": label, "armature_object": armature.name, "bone_count": len(bones),
            "deform_bones": deform, "non_deform_bones": len(bones) - deform,
            "root_bone_count": len(roots), "root_bones": "; ".join(r["name"] for r in roots),
            "root_head_x_m": main_root["head"][0] if main_root else None,
            "root_head_y_m": main_root["head"][1] if main_root else None,
            "root_head_z_m": main_root["head"][2] if main_root else None,
            "root_at_origin": (max(abs(v) for v in main_root["head"]) <= 1e-3) if main_root else None,
            "hips_bone": hips.name if hips is not None else "",
            "hips_height_m": (armature.matrix_world @ hips.head_local).z if hips is not None else None,
            "max_depth": max(b["depth"] for b in bones) if bones else 0,
            "deepest_chain": _deepest_chain(bones) if bones else "",
            "object_scale": _vec(scale), "object_rotation_deg": _vec(rotation, 2),
            "object_location_m": _vec(armature.matrix_world.translation),
            "rest_height_m": (bounds[1][2] - bounds[0][2]) if bounds else None,
            "rest_lowest_z_m": bounds[0][2] if bounds else None,
            "rest_width_x_m": (bounds[1][0] - bounds[0][0]) if bounds else None,
            "rest_depth_y_m": (bounds[1][1] - bounds[0][1]) if bounds else None,
            "height_in_unreal_units_at_100_per_m": ((bounds[1][2] - bounds[0][2]) * 100.0) if bounds else None,
            "facing_in_blender": facing, "naming_style": _naming_style(names),
            "names_unreal_would_change": len(changed), "helper_bones": len(helpers),
            "unreal_auto_template": best_template,
            "ue5_mannequin_match": mannequin_found,
            "ue5_mannequin_missing": mannequin_missing,
            "other_template_matches": "; ".join(others),
            "warnings": " | ".join(warnings),
        })
        for bone in bones:
            unreal_name = common.unreal_sanitize_bone_name(bone["name"])
            rows["bones"].append({
                "file": label, "armature_object": armature.name, "index": bone["index"],
                "bone": bone["name"], "parent": bone["parent"], "depth": bone["depth"],
                "deform": bone["deform"], "children": bone["children"],
                "head_x_m": bone["head"][0], "head_y_m": bone["head"][1], "head_z_m": bone["head"][2],
                "length_m": bone["length_m"], "name_in_unreal": unreal_name,
                "name_changes_in_unreal": unreal_name != bone["name"],
            })

        root_name = main_root["name"] if main_root else ""
        hips_name = hips.name if hips is not None else ""
        for action, slot in common.actions_for_armature(armature):
            by_slot, object_paths = common.action_bone_channels(action)
            key = slot.identifier if slot else ""
            animated = set(by_slot.get(key, {})) & set(names)
            object_curves = "location" in object_paths.get(key, set())
            start, end = (float(v) for v in action.frame_range)
            times = common.action_key_times(action, slot)
            gaps = [round(b - a, 4) for a, b in zip(times, times[1:]) if b - a > 1e-4]
            step = min(gaps) if gaps else None
            whole = all(abs(t - round(t)) < 1e-3 for t in times) if times else None
            common.assign_action(armature, action, slot)
            travel = _travel(scene, armature, root_name, hips_name, start, end, max_samples)
            clip = _clip_name(action.name, object_names)
            header_duration = header_clips.get(action.name, header_clips.get(clip))
            if header_duration is None:
                for header_name, value in header_clips.items():
                    if common.norm(_clip_name(header_name, object_names)) == common.norm(clip):
                        header_duration = value
                        break
            duration = (end - start) / scene_fps
            root, hip = travel["root"], travel["hips"]
            rows["clips"].append({
                "file": label, "armature_object": armature.name, "clip": clip, "action_name": action.name,
                "frame_start": start, "frame_end": end, "frames": int(round(end - start)) + 1,
                "scene_fps": float(scene_fps), "duration_s": duration,
                "file_fps": file_fps, "file_fps_basis": fps_basis,
                "key_step_frames": step, "keys_on_whole_frames": whole,
                "animated_bones": len(animated), "object_level_curves": object_curves,
                "root_bone": root_name,
                "root_net_x_m": root["net"].x if root else None, "root_net_y_m": root["net"].y if root else None,
                "root_net_z_m": root["net"].z if root else None,
                "root_path_m": root["path"] if root else None, "root_max_from_start_m": root["max"] if root else None,
                "hips_net_x_m": hip["net"].x if hip else None, "hips_net_y_m": hip["net"].y if hip else None,
                "hips_net_z_m": hip["net"].z if hip else None,
                "hips_path_m": hip["path"] if hip else None, "hips_max_horizontal_m": hip["max_flat"] if hip else None,
                "travel": _classify(travel, object_curves),
                "first_and_last_pose_match": travel["first_last_match"],
                "name_hints": _name_hints(clip),
                "header_duration_s": header_duration,
                "matches_header": (abs(header_duration - duration) <= 1.5 / scene_fps) if header_duration is not None else None,
            })
        common.assign_action(armature, None)

    by_name = {a.name: a for a in armatures}
    for mesh in all_meshes:
        stats = common.mesh_stats(mesh)
        triangles_total += stats["triangles"]
        owner = by_name.get(mesh_owner.get(mesh.name, ""))
        bounds = common.world_bbox_at_rest(owner, [mesh]) if owner is not None else None
        if bounds:
            size = tuple(bounds[1][i] - bounds[0][i] for i in range(3))
        else:
            size = tuple(mesh.dimensions)
        rows["meshes"].append({
            "file": label, "mesh_object": mesh.name, "armature_object": mesh_owner.get(mesh.name, ""),
            "size_x_m": size[0], "size_y_m": size[1], "size_z_m": size[2], **stats,
        })

    used_actions = {row["action_name"] for row in rows["clips"]}
    unused = sorted(a.name for a in bpy.data.actions if a.name not in used_actions)
    if unused:
        notes.append(f"{len(unused)} actions animate no bone of a skeleton here: " + ", ".join(unused[:6]) + (" ..." if len(unused) > 6 else ""))
    if not armatures:
        notes.append("no skeleton in this file")
    file_row.update({
        "skeletons": len(armatures), "meshes": len(all_meshes), "clips": len(rows["clips"]),
        "triangles_total": triangles_total, "notes": " | ".join(notes),
    })
    rows["files"].append(file_row)
    return rows


def run(inputs, out_dir, prefix="inventory", unpack_dir=None, ue_source=None, max_samples=48, quiet=False):
    """Inventory every asset under `inputs`; write the CSV files. Returns the tables."""
    assets, notes = common.collect_assets(inputs, unpack_dir)
    for note in notes:
        print("note:", note)
    templates = {}
    if ue_source:
        templates = common.load_unreal_templates(ue_source)
        print(f"Unreal skeleton templates read from the engine source: {', '.join(sorted(templates)) or 'none found'}")
    if not assets:
        # Write nothing: header-only CSV files would look like an inventory that found nothing.
        print("No .glb, .gltf, .fbx or .blend file was found, so no CSV file was written.")
        print("Nothing has been downloaded yet; see README.md in this folder for what a person has to fetch first.")
        return {"files": [], "skeletons": [], "bones": [], "clips": [], "meshes": []}
    paths = [a["path"] for a in assets]
    label_root = os.path.commonpath(paths) if len(paths) > 1 else (os.path.dirname(paths[0]) if paths else os.getcwd())
    if os.path.isfile(label_root):
        label_root = os.path.dirname(label_root)
    for item in inputs:
        if os.path.isdir(item) and all(common.is_inside(p, item) for p in paths):
            label_root = os.path.abspath(item)
            break
    tables = {"files": [], "skeletons": [], "bones": [], "clips": [], "meshes": []}
    for asset in assets:
        if not quiet:
            print("reading", asset["path"])
        rows = inventory_file(asset, label_root, templates, max_samples)
        for key in tables:
            tables[key].extend(rows[key])
    headers = {"files": FILES_HEADER, "skeletons": SKELETONS_HEADER, "bones": BONES_HEADER,
               "clips": CLIPS_HEADER, "meshes": MESHES_HEADER}
    written = {}
    for key, header in headers.items():
        target = os.path.join(out_dir, f"{prefix}_{key}.csv")
        common.write_csv(target, header, tables[key])
        written[key] = target
    print(f"inventory: {len(tables['files'])} files, {len(tables['skeletons'])} skeletons, "
          f"{len(tables['clips'])} clips, {len(tables['meshes'])} meshes")
    for key in ("files", "skeletons", "bones", "clips", "meshes"):
        print("wrote", common.rel_to_repo(written[key]))
    return tables


def main():
    parser = argparse.ArgumentParser(description="Inventory of animation-library files.")
    parser.add_argument("--input", action="append", default=None)
    parser.add_argument("--out-dir", default=common.HERE)
    parser.add_argument("--prefix", default="inventory")
    parser.add_argument("--unpack-dir", default=None)
    parser.add_argument("--ue-source", default=None)
    parser.add_argument("--max-samples", type=int, default=48)
    args = parser.parse_args(common.script_args())
    inputs = args.input or [common.DEFAULT_CACHE]
    run([os.path.abspath(p) for p in inputs], os.path.abspath(args.out_dir), args.prefix,
        os.path.abspath(args.unpack_dir) if args.unpack_dir else None,
        os.path.abspath(args.ue_source) if args.ue_source else None, max(args.max_samples, 2))


if __name__ == "__main__":
    main()
