"""Render labelled contact sheets of animation clips on the library's own character.

What it makes: JPEG images, 1600 px wide, six clips per sheet. Each clip is
shown as three poses (at 20 %, 50 % and 80 % of the clip) in neutral grey,
seen from the front three-quarter side, with a 2 m height bar, the clip's
name, its length, its frame rate and whether it travels. A small CSV lists
which wanted clips were found and which were not.

How to run (either form), from any folder:
    blender --background --python render_contact_sheet.py -- [options]
    <python with bpy> render_contact_sheet.py -- [options]

Options:
    --input PATH      file, folder or .zip with the library files; repeatable.
                      Default: Art/ThirdParty/_cache/quaternius
    --wanted CSV      which clips to show, in order of importance.
                      Default: contact_sheet_clips.csv in this folder.
    --all-clips       ignore the wanted list and show every clip found.
    --max-clips N     at most N clips (default 18)
    --out-dir PATH    where the images go. Default: docs/art/previews/animlib
    --name NAME       start of the image file names. Default: animlib_contact_sheet
    --list-csv PATH   where the found/not-found list goes.
                      Default: contact_sheet_result.csv in this folder.
    --title TEXT      first line of the banner on every sheet.
    --samples N       Cycles samples per pixel (default 32)
    --unpack-dir PATH where .zip archives are unpacked (default: next to them)

Rendering uses Cycles on the CPU with two threads, because that is the one
renderer that works on a machine without a graphics card. One sheet takes
about a minute. Re-running overwrites the images.
"""

import argparse
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animlib_common as common  # noqa: E402
import inventory_library as inventory  # noqa: E402

DEFAULT_OUT = os.path.join(common.REPO_ROOT, "docs", "art", "previews", "animlib")
DEFAULT_WANTED = os.path.join(common.HERE, "contact_sheet_clips.csv")
DEFAULT_LIST = os.path.join(common.HERE, "contact_sheet_result.csv")
POSE_FRACTIONS = (0.2, 0.5, 0.8)
MAX_FILE_BYTES = 400 * 1024

# Sheet layout, in metres of scene space.
SLOT_W = 1.6          # width given to one pose
BAR_W = 0.45          # room for the height bar at the left of a cell
CELL_GAP = 0.3
MARGIN = 0.2
FIGURE_ZONE = 2.45    # floor to top of a cell
LABEL_ZONE = 0.62     # below the floor
TITLE_ZONE = 0.95
COLUMNS = 2
ROWS = 3
PITCH_DEG = 12.0      # the camera looks slightly down
YAW_DEG = 30.0        # the figure is turned for a three-quarter view
IMAGE_W = 1600


# --------------------------------------------------------------------------
# Choosing clips
# --------------------------------------------------------------------------

def _words(name):
    out = []
    for token in common.tokens(name):
        for part in filter(None, __import__("re").split(r"(\d+)", token)):
            out.append(str(int(part)) if part.isdigit() else part)
    return out


_IGNORED = {"loop", "rm", "ip", "inplace", "anim", "armature", "ual", "ual1", "ual2"}


def match_score(wanted_name, clip_name):
    """None when the clip is not the wanted one; lower is a closer match."""
    if common.norm(wanted_name) == common.norm(clip_name):
        return 0
    want, have = set(_words(wanted_name)), set(_words(clip_name))
    if not want:
        return None
    if want - _IGNORED == have - _IGNORED and want - _IGNORED:
        return 1 + (1 if "rm" in have else 0)
    if want <= have:
        extra = have - want
        if extra <= _IGNORED:
            return 2 + (1 if "rm" in extra else 0)
    return None


def choose_clips(available, wanted_rows, max_clips, all_clips=False):
    """Pick clips to show.

    available: list of dicts with at least 'clip' and 'file'.
    Returns (chosen list of (wanted_row_or_None, clip dict), not_found rows).
    """
    if all_clips:
        ordered = sorted(available, key=lambda c: (c["clip"].lower(), c["file"]))
        seen, chosen = set(), []
        for clip in ordered:
            if common.norm(clip["clip"]) in seen:
                continue
            seen.add(common.norm(clip["clip"]))
            chosen.append((None, clip))
        return chosen[:max_clips], []
    chosen, missing, used = [], [], set()
    for row in wanted_rows:
        candidates = [row["wanted_clip"]] + [n.strip() for n in row.get("also_try", "").split(";") if n.strip()]
        best = None
        for rank, candidate in enumerate(candidates):
            for index, clip in enumerate(available):
                if index in used:
                    continue
                score = match_score(candidate, clip["clip"])
                if score is None:
                    continue
                key = (rank, score, clip["file"].lower(), index)
                if best is None or key < best[0]:
                    best = (key, index)
        if best is None:
            missing.append(row)
        elif len(chosen) < max_clips:
            used.add(best[1])
            chosen.append((row, available[best[1]]))
    return chosen, missing


# --------------------------------------------------------------------------
# Capturing poses from the library files
# --------------------------------------------------------------------------

def _capture_pose(armature, meshes, yaw_fix):
    """Current deformed shape of the character as plain arrays (world metres)."""
    import bpy
    import numpy as np

    graph = bpy.context.evaluated_depsgraph_get()
    all_co, all_loops, all_starts, all_totals, all_smooth = [], [], [], [], []
    offset, loop_offset = 0, 0
    for obj in meshes:
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        count, polys, loops = len(mesh.vertices), len(mesh.polygons), len(mesh.loops)
        co = np.empty(count * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        world = np.array(evaluated.matrix_world, dtype=np.float64)
        co = (co @ world[:3, :3].T + world[:3, 3]).astype(np.float32)
        loop_vertex = np.empty(loops, dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", loop_vertex)
        starts = np.empty(polys, dtype=np.int32)
        totals = np.empty(polys, dtype=np.int32)
        smooth = np.empty(polys, dtype=bool)
        mesh.polygons.foreach_get("loop_start", starts)
        mesh.polygons.foreach_get("loop_total", totals)
        mesh.polygons.foreach_get("use_smooth", smooth)
        evaluated.to_mesh_clear()
        all_co.append(co)
        all_loops.append(loop_vertex + offset)
        all_starts.append(starts + loop_offset)
        all_totals.append(totals)
        all_smooth.append(smooth)
        offset += count
        loop_offset += loops
    if not all_co:
        return None
    co = np.concatenate(all_co)
    turn = math.radians(yaw_fix)
    cos_t, sin_t = math.cos(turn), math.sin(turn)
    x, y = co[:, 0].copy(), co[:, 1].copy()
    co[:, 0], co[:, 1] = cos_t * x - sin_t * y, sin_t * x + cos_t * y
    return {"co": co, "loops": np.concatenate(all_loops), "starts": np.concatenate(all_starts),
            "totals": np.concatenate(all_totals), "smooth": np.concatenate(all_smooth)}


_FACING_TO_YAW = {"-Y": 0.0, "+Y": 180.0, "+X": -90.0, "-X": 90.0, "": 0.0}


def list_clips(assets):
    """Every clip in the given asset files, without capturing anything yet."""
    import bpy

    found = []
    label_root = os.path.commonpath([a["path"] for a in assets]) if len(assets) > 1 else os.path.dirname(assets[0]["path"])
    order = {".glb": 0, ".gltf": 0, ".fbx": 1, ".blend": 2}
    for asset in sorted(assets, key=lambda a: (order.get(os.path.splitext(a["path"])[1].lower(), 9), a["path"].lower())):
        path = asset["path"]
        label = os.path.relpath(path, label_root).replace(os.sep, "/")
        common.reset_scene(30)
        try:
            common.import_asset(path)
        except Exception as error:
            print(f"skipped {label}: {str(error).strip().splitlines()[-1] if str(error).strip() else error}")
            continue
        names = {o.name for o in bpy.data.objects}
        for armature in common.armature_objects():
            if not common.skinned_meshes(armature):
                continue
            for action, _slot in common.actions_for_armature(armature):
                found.append({"clip": inventory._clip_name(action.name, names), "action": action.name,
                              "file": label, "path": path, "armature": armature.name})
    return found


def capture(chosen):
    """Load each needed file once and capture three poses per chosen clip."""
    import bpy

    by_path = {}
    for item in chosen:
        by_path.setdefault(item[1]["path"], []).append(item)
    captured = {}
    for path in sorted(by_path):
        ext = os.path.splitext(path)[1].lower()
        fps, basis = None, "frame rate not stored in the file"
        if ext in (".glb", ".gltf"):
            rates = [a["fps_estimate"] for a in common.gltf_facts(path)["animations"] if a["fps_estimate"]]
            if rates:
                fps, basis = max(set(rates), key=rates.count), "estimated from key spacing"
        elif ext == ".fbx":
            facts = common.fbx_facts(path)
            if facts["declared_fps"]:
                fps, basis = facts["declared_fps"], "from the FBX header"
        scene = common.reset_scene(int(round(fps)) if fps else 30)
        common.import_asset(path)
        scene = bpy.context.scene
        scene_fps = scene.render.fps / scene.render.fps_base
        if ext == ".blend":
            basis = "frame rate of the .blend scene"
        for armature in common.armature_objects():
            meshes = common.skinned_meshes(armature)
            if not meshes:
                continue
            yaw_fix = _FACING_TO_YAW.get(common.facing_axis(armature), 0.0)
            bones = common.bone_rows(armature)
            roots = [b["name"] for b in bones if not b["parent"]]
            hips = common.find_hips(armature)
            bounds = common.world_bbox_at_rest(armature, meshes)
            actions = {action.name: (action, slot) for action, slot in common.actions_for_armature(armature)}
            for wanted_row, clip in by_path[path]:
                if clip["armature"] != armature.name or clip["action"] not in actions:
                    continue
                action, slot = actions[clip["action"]]
                start, end = (float(v) for v in action.frame_range)
                common.assign_action(armature, action, slot)
                travel = inventory._travel(scene, armature, roots[0] if roots else "", hips.name if hips else "", start, end, 32)
                by_slot, object_paths = common.action_bone_channels(action)
                object_curves = "location" in object_paths.get(slot.identifier if slot else "", set())
                poses = []
                fractions = POSE_FRACTIONS if end - start >= 2 else (0.0,)
                for fraction in fractions:
                    frame = start + (end - start) * fraction
                    whole = int(math.floor(frame))
                    scene.frame_set(whole, subframe=frame - whole)
                    shape = _capture_pose(armature, meshes, yaw_fix)
                    if shape is not None:
                        shape["frame_index"] = int(round(frame - start)) + 1
                        poses.append(shape)
                captured[(path, clip["action"])] = {
                    "poses": poses, "frames": int(round(end - start)) + 1, "fps": scene_fps, "fps_basis": basis,
                    "travel": inventory._classify(travel, object_curves),
                    "root_travel_m": travel["root"]["max"] if travel["root"] else 0.0,
                    "hips_travel_m": travel["hips"]["max_flat"] if travel["hips"] else 0.0,
                    "rest_height_m": (bounds[1][2] - bounds[0][2]) if bounds else None,
                }
            common.assign_action(armature, None)
    return captured


# --------------------------------------------------------------------------
# Building and rendering a sheet
# --------------------------------------------------------------------------

def _material(name, colour, emission=False, roughness=0.7):
    import bpy
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    if emission:
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (*colour, 1.0)
        shader.inputs["Strength"].default_value = 1.0
        links.new(shader.outputs[0], output.inputs["Surface"])
    else:
        shader = nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = (*colour, 1.0)
        shader.inputs["Roughness"].default_value = roughness
        links.new(shader.outputs[0], output.inputs["Surface"])
    return material


def _box(name, low, high, material, collection, shadow=True):
    import bpy
    x0, y0, z0 = low
    x1, y1, z1 = high
    vertices = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.visible_shadow = shadow
    return obj


def _text(body, position, size, material, collection, rotation, align="LEFT"):
    import bpy
    curve = bpy.data.curves.new("label", 'FONT')
    curve.body = body
    curve.size = size
    curve.align_x = align
    curve.align_y = 'TOP_BASELINE'
    curve.materials.append(material)
    obj = bpy.data.objects.new("label", curve)
    collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = rotation
    obj.visible_shadow = False
    return obj


def _pose_object(shape, name, material, collection):
    import bpy
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(shape["co"]))
    mesh.vertices.foreach_set("co", shape["co"].reshape(-1))
    mesh.loops.add(len(shape["loops"]))
    mesh.loops.foreach_set("vertex_index", shape["loops"])
    mesh.polygons.add(len(shape["starts"]))
    mesh.polygons.foreach_set("loop_start", shape["starts"])
    mesh.polygons.foreach_set("loop_total", shape["totals"])
    mesh.polygons.foreach_set("use_smooth", shape["smooth"])
    mesh.update(calc_edges=True)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def _travel_text(info):
    kind = info["travel"]
    if kind == inventory.TRAVEL_ROOT:
        return f"root motion, root bone moves {info['root_travel_m']:.2f} m"
    if kind == inventory.TRAVEL_HIPS:
        return f"hips move {info['hips_travel_m']:.2f} m but the root bone does not"
    if kind == inventory.TRAVEL_OBJECT:
        return "travel is keyed on the armature object"
    return "in place"


def render_sheet(cells, sheet_index, sheet_count, title, subtitle, out_path, samples):
    """Build one sheet scene from captured poses and render it to a JPEG."""
    import bpy
    import numpy as np
    from mathutils import Vector

    scene = common.reset_scene(30)
    collection = scene.collection
    pitch = math.radians(PITCH_DEG)
    up = Vector((0.0, math.sin(pitch), math.cos(pitch)))        # screen "up" in world space
    forward = Vector((0.0, math.cos(pitch), -math.sin(pitch)))  # the way the camera looks
    rotation = (math.radians(90.0) - pitch, 0.0, 0.0)

    cell_w = BAR_W + SLOT_W * len(POSE_FRACTIONS)
    row_h = FIGURE_ZONE + LABEL_ZONE
    sheet_w = 2 * MARGIN + COLUMNS * cell_w + (COLUMNS - 1) * CELL_GAP
    sheet_h = TITLE_ZONE + ROWS * row_h + MARGIN

    clay = _material("M_Figure_Grey", (0.36, 0.36, 0.36))
    floor = _material("M_Floor_Grey", (0.62, 0.62, 0.62))
    ink = _material("M_Label_Ink", (0.03, 0.03, 0.03), emission=True)
    soft_ink = _material("M_Label_SoftInk", (0.25, 0.25, 0.25), emission=True)
    band = _material("M_Band", (0.16, 0.16, 0.16), emission=True)
    paper = _material("M_Band_Text", (0.92, 0.92, 0.92), emission=True)

    def at(x, s, toward_camera=0.0):
        """World point for screen position x (m from the left) and s (m from the top)."""
        return Vector((x - sheet_w / 2.0, 0.0, 0.0)) + up * (sheet_h / 2.0 - s) - forward * toward_camera

    # Title band: a flat dark strip facing the camera, with light text.
    strip = _box("title_band", (-sheet_w / 2.0, -0.01, -TITLE_ZONE / 2.0 + 0.06),
                 (sheet_w / 2.0, 0.01, TITLE_ZONE / 2.0 - 0.04), band, collection, shadow=False)
    strip.rotation_euler = (-pitch, 0.0, 0.0)
    strip.location = at(sheet_w / 2.0, TITLE_ZONE / 2.0, toward_camera=3.0)
    _text(title, at(MARGIN + 0.1, 0.42, 3.2), 0.27, paper, collection, rotation)
    _text(f"{subtitle}   Sheet {sheet_index} of {sheet_count}.", at(MARGIN + 0.1, 0.74, 3.2), 0.15, paper, collection, rotation)

    for index, cell in enumerate(cells):
        column, row = index % COLUMNS, index // COLUMNS
        left = MARGIN + column * (cell_w + CELL_GAP)
        floor_s = TITLE_ZONE + row * row_h + FIGURE_ZONE     # screen height of the floor line
        origin = at(left, floor_s)                           # floor level, left edge of the cell
        info, clip, wanted = cell["info"], cell["clip"], cell["wanted"]

        _box("floor", (origin.x + 0.02, origin.y - 0.8, origin.z - 0.03),
             (origin.x + cell_w - 0.02, origin.y + 0.8, origin.z), floor, collection, shadow=False)

        # Height bar: 2 m tall, a tick every half metre, with labels at 1 m and 2 m.
        bar_x = origin.x + 0.30
        _box("bar", (bar_x, origin.y - 0.75, origin.z), (bar_x + 0.025, origin.y - 0.73, origin.z + 2.0), ink, collection, shadow=False)
        for tick in range(0, 5):
            height = tick * 0.5
            width = 0.12 if tick % 2 == 0 else 0.07
            _box("tick", (bar_x - width, origin.y - 0.75, origin.z + height - 0.008),
                 (bar_x + 0.025, origin.y - 0.73, origin.z + height + 0.008), ink, collection, shadow=False)
        for metres in (1, 2):
            _text(f"{metres} m", Vector((bar_x - 0.28, origin.y - 0.76, origin.z + metres + 0.02)), 0.10, ink, collection, rotation)

        for slot, shape in enumerate(info["poses"]):
            co = shape["co"].copy()
            yaw = math.radians(YAW_DEG)
            cos_y, sin_y = math.cos(yaw), math.sin(yaw)
            x, y = co[:, 0].copy(), co[:, 1].copy()
            co[:, 0], co[:, 1] = cos_y * x - sin_y * y, sin_y * x + cos_y * y
            centre_x = (co[:, 0].min() + co[:, 0].max()) / 2.0
            centre_y = (co[:, 1].min() + co[:, 1].max()) / 2.0
            lift = 0.0
            top = float(co[:, 2].max())
            if top > FIGURE_ZONE - 0.12:
                lift = top - (FIGURE_ZONE - 0.12)
            slot_x = origin.x + BAR_W + SLOT_W * (slot + 0.5)
            co[:, 0] += slot_x - centre_x
            co[:, 1] += origin.y - centre_y
            co[:, 2] += origin.z - lift
            placed = dict(shape)
            placed["co"] = co.astype(np.float32)
            _pose_object(placed, f"pose_{index}_{slot}", clay, collection)
            caption = f"frame {shape['frame_index']}" + (f" (shown {lift:.1f} m lower)" if lift > 0.01 else "")
            _text(caption, Vector((slot_x, origin.y, origin.z)) - up * 0.13 - forward * 1.5, 0.085, soft_ink, collection, rotation, align="CENTER")

        label_at = Vector((origin.x + 0.08, origin.y, origin.z)) - forward * 1.5
        _text(clip["clip"], label_at - up * 0.34, 0.17, ink, collection, rotation)
        seconds = (info["frames"] - 1) / info["fps"] if info["fps"] else 0.0
        facts = (f"{info['frames']} frames at {common.fmt(info['fps'], 2)} fps ({info['fps_basis']}), "
                 f"{seconds:.2f} s; {_travel_text(info)}")
        _text(facts, label_at - up * 0.47, 0.085, ink, collection, rotation)
        note = f"file: {clip['file']}"
        if wanted is not None and wanted.get("shows"):
            note = f"{wanted['shows']}   |   " + note
        _text(note, label_at - up * 0.585, 0.08, soft_ink, collection, rotation)

    # Light: one soft sun from the upper left on the camera side, plus even sky light.
    sun_data = bpy.data.lights.new("sun", 'SUN')
    sun_data.energy = 2.4
    sun_data.angle = math.radians(12.0)
    sun = bpy.data.objects.new("sun", sun_data)
    collection.objects.link(sun)
    sun.rotation_euler = Vector((0.45, 0.72, -0.53)).to_track_quat('-Z', 'Y').to_euler()

    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputWorld")
    seen = nodes.new("ShaderNodeBackground")
    seen.inputs["Color"].default_value = (0.74, 0.74, 0.74, 1.0)
    seen.inputs["Strength"].default_value = 1.0
    light = nodes.new("ShaderNodeBackground")
    light.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    light.inputs["Strength"].default_value = 0.62
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(light.outputs[0], mix.inputs[1])
    links.new(seen.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])

    camera_data = bpy.data.cameras.new("camera")
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = sheet_w
    camera_data.clip_start, camera_data.clip_end = 0.1, 200.0
    camera = bpy.data.objects.new("camera", camera_data)
    collection.objects.link(camera)
    camera.location = -forward * 40.0
    camera.rotation_euler = rotation
    scene.camera = camera

    render = scene.render
    render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    render.threads_mode = 'FIXED'
    render.threads = 2
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    try:
        scene.cycles.use_denoising = True
    except (AttributeError, TypeError):
        pass
    try:
        scene.view_settings.view_transform = 'Standard'
    except TypeError:
        pass
    render.resolution_x = IMAGE_W
    render.resolution_y = int(round(IMAGE_W * sheet_h / sheet_w))
    render.resolution_percentage = 100
    render.film_transparent = False
    render.image_settings.file_format = 'JPEG'
    render.image_settings.color_mode = 'RGB'
    render.image_settings.quality = 85
    render.filepath = out_path
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    try:
        bpy.ops.render.render(write_still=True)
    except RuntimeError:
        scene.cycles.use_denoising = False
        bpy.ops.render.render(write_still=True)
    quality = 85
    while os.path.getsize(out_path) > MAX_FILE_BYTES and quality > 45:
        quality -= 10
        render.image_settings.quality = quality
        bpy.data.images["Render Result"].save_render(out_path, scene=scene)
    return os.path.getsize(out_path), quality, (render.resolution_x, render.resolution_y)


def run(inputs, out_dir, name, wanted_csv, list_csv, title, max_clips=18, samples=32,
        all_clips=False, unpack_dir=None, subtitle=None):
    assets, notes = common.collect_assets(inputs, unpack_dir)
    for note in notes:
        print("note:", note)
    if not assets:
        print("No .glb, .gltf, .fbx or .blend file was found, so there is nothing to render.")
        print("See README.md in this folder for what a person has to download first.")
        return []
    wanted_rows = common.read_csv(wanted_csv) if (wanted_csv and os.path.isfile(wanted_csv) and not all_clips) else []
    available = list_clips(assets)
    chosen, missing = choose_clips(available, wanted_rows, max_clips, all_clips or not wanted_rows)
    captured = capture(chosen)
    cells = []
    for wanted, clip in chosen:
        info = captured.get((clip["path"], clip["action"]))
        if info and info["poses"]:
            cells.append({"wanted": wanted, "clip": clip, "info": info})
    per_sheet = COLUMNS * ROWS
    sheets = [cells[i:i + per_sheet] for i in range(0, len(cells), per_sheet)]
    heights = sorted({round(c["info"]["rest_height_m"], 2) for c in cells if c["info"]["rest_height_m"]})
    if subtitle is None:
        subtitle = ("Three poses per clip at 20, 50 and 80 % of its length. Neutral grey, bar = 2 m."
                    + (f" Character height at rest: {', '.join(f'{h:.2f} m' for h in heights)}." if heights else ""))
    written = []
    for number, sheet in enumerate(sheets, start=1):
        target = os.path.join(out_dir, f"{name}_{number:02d}.jpg")
        size, quality, resolution = render_sheet(sheet, number, len(sheets), title, subtitle, target, samples)
        print(f"wrote {common.rel_to_repo(target)}: {resolution[0]}x{resolution[1]} px, {size} bytes, JPEG quality {quality}")
        written.append(target)
    rows = []
    for wanted, clip in chosen:
        info = captured.get((clip["path"], clip["action"]), {})
        rows.append({"status": "shown" if info.get("poses") else "found but not rendered",
                     "wanted_clip": wanted["wanted_clip"] if wanted else "", "library": wanted.get("library", "") if wanted else "",
                     "clip_in_file": clip["clip"], "file": clip["file"], "frames": info.get("frames"),
                     "fps": info.get("fps"), "travel": info.get("travel", "")})
    for wanted in missing:
        rows.append({"status": "not found in the files given", "wanted_clip": wanted["wanted_clip"],
                     "library": wanted.get("library", ""), "clip_in_file": "", "file": "", "frames": None, "fps": None, "travel": ""})
    if list_csv:
        common.write_csv(list_csv, ["status", "wanted_clip", "library", "clip_in_file", "file", "frames", "fps", "travel"], rows)
        print("wrote", common.rel_to_repo(list_csv))
    print(f"contact sheet: {len(cells)} clips on {len(sheets)} sheets; {len(missing)} wanted clips not found")
    return written


def main():
    parser = argparse.ArgumentParser(description="Render contact sheets of animation clips.")
    parser.add_argument("--input", action="append", default=None)
    parser.add_argument("--wanted", default=DEFAULT_WANTED)
    parser.add_argument("--all-clips", action="store_true")
    parser.add_argument("--max-clips", type=int, default=18)
    parser.add_argument("--out-dir", default=DEFAULT_OUT)
    parser.add_argument("--name", default="animlib_contact_sheet")
    parser.add_argument("--list-csv", default=DEFAULT_LIST)
    parser.add_argument("--title", default="Animation library contact sheet")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--unpack-dir", default=None)
    args = parser.parse_args(common.script_args())
    inputs = [os.path.abspath(p) for p in (args.input or [common.DEFAULT_CACHE])]
    run(inputs, os.path.abspath(args.out_dir), args.name, os.path.abspath(args.wanted),
        os.path.abspath(args.list_csv) if args.list_csv else None, args.title,
        max(1, min(args.max_clips, 60)), max(args.samples, 1), args.all_clips,
        os.path.abspath(args.unpack_dir) if args.unpack_dir else None)


if __name__ == "__main__":
    main()
