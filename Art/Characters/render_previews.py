"""Render the preview images of the placeholder mannequin.

Makes (in docs/art/previews/characters/):
    mannequin_turnaround.jpg   front, side, back and three-quarter views with a height ruler
    mannequin_skeleton.jpg     the test skeleton drawn over the mesh, with bone names and bone axes
    limb_sweep_strip.jpg       the peak pose of every beat of the limb-sweep clip
    ready_idle.jpg             the neutral ready pose of the idle clip from three sides
    root_motion.jpg            the root-motion clip: start, middle and end on a floor ruler
    distance_read.jpg          the mannequin seen from behind the shoulder, with a second one 12 m away

Needs Art/Source/Characters/SK_TestMannequin.blend (run build_test_mannequin.py first).

Run with the bpy module:
    python Art/Characters/render_previews.py
or with a normal Blender:
    blender --background --python Art/Characters/render_previews.py

Optional arguments (after a "--" marker):
    --only NAME [NAME ...]   render only these images (names without .jpg)
    --samples N              Cycles samples per pixel (default 48)
    --out DIR                write the images somewhere else

Only the Cycles renderer on the CPU is used, with two render threads, so the
script also runs on a machine without a graphics card.
"""

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from charpipe import cli, mannequin, rules  # noqa: E402
from charpipe.scene_utils import (assign_action, find_action_channelbag, make_scene_active,  # noqa: E402
                                  reset_pose_to_rest)

MAX_BYTES = 400 * 1024
TEXT_COLOUR = (0.02, 0.02, 0.02)
GUIDE_COLOUR = (0.30, 0.30, 0.30)
BONE_COLOUR = (1.00, 0.42, 0.00)
ROOT_COLOUR = (0.85, 0.00, 0.55)
AXIS_COLOURS = {"X": (0.90, 0.05, 0.05), "Y": (0.05, 0.60, 0.05), "Z": (0.05, 0.20, 0.95)}


# ---------------------------------------------------------------------------
# Scene set-up
# ---------------------------------------------------------------------------

def open_mannequin(blend_path):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    arm_obj = bpy.data.objects[rules.ARMATURE_NAME]
    mesh_obj = bpy.data.objects[mannequin.MESH_NAME]
    return arm_obj, mesh_obj


def new_studio_scene(name, samples, background=0.80):
    """An empty scene with neutral light, set up for Cycles on the CPU."""
    scene = bpy.data.scenes.new(name)
    make_scene_active(scene)
    render = scene.render
    render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.transparent_max_bounces = 16
    render.threads_mode = 'FIXED'
    render.threads = 2
    render.image_settings.file_format = 'JPEG'
    render.image_settings.quality = 88
    render.image_settings.color_mode = 'RGB'
    render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.display_settings.display_device = 'sRGB'

    # World: a flat grey that the camera sees, and a softer grey as fill light.
    world = bpy.data.worlds.new(name + "_World")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    mix = nodes.new("ShaderNodeMixShader")
    light_path = nodes.new("ShaderNodeLightPath")
    fill = nodes.new("ShaderNodeBackground")
    fill.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    fill.inputs["Strength"].default_value = 0.55
    seen = nodes.new("ShaderNodeBackground")
    seen.inputs["Color"].default_value = (background, background, background, 1.0)
    seen.inputs["Strength"].default_value = 1.0
    links.new(light_path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    links.new(fill.outputs["Background"], mix.inputs[1])
    links.new(seen.outputs["Background"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    scene.world = world
    return scene


def add_sun(scene, direction_deg=(55.0, 0.0, 25.0), strength=2.6):
    light = bpy.data.lights.new(scene.name + "_Sun", 'SUN')
    light.energy = strength
    light.angle = math.radians(6.0)
    obj = bpy.data.objects.new(light.name, light)
    obj.rotation_euler = tuple(math.radians(v) for v in direction_deg)
    scene.collection.objects.link(obj)
    return obj


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def add_ortho_camera(scene, location, target, width_m, resolution):
    cam = bpy.data.cameras.new(scene.name + "_Cam")
    cam.type = 'ORTHO'
    # Blender's orthographic scale is the size of the longer side of the picture.
    cam.ortho_scale = width_m * max(1.0, resolution[1] / resolution[0])
    cam.clip_start, cam.clip_end = 0.1, 200.0
    obj = bpy.data.objects.new(cam.name, cam)
    obj.location = location
    scene.collection.objects.link(obj)
    look_at(obj, target)
    scene.camera = obj
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    return obj


def add_perspective_camera(scene, location, target, focal_mm, resolution):
    cam = bpy.data.cameras.new(scene.name + "_Cam")
    cam.type = 'PERSP'
    cam.lens = focal_mm
    cam.clip_start, cam.clip_end = 0.05, 500.0
    obj = bpy.data.objects.new(cam.name, cam)
    obj.location = location
    scene.collection.objects.link(obj)
    look_at(obj, target)
    scene.camera = obj
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    return obj


def flat_material(name, colour, emission=True, alpha=1.0):
    """A plain material: unlit (emission) for labels and guides, or lit and see-through."""
    material = bpy.data.materials.get(name)
    if material is not None:
        return material
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    if emission:
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
        shader.inputs["Strength"].default_value = 1.0
    else:
        shader = nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
    if alpha < 1.0:
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        links.new(transparent.outputs["BSDF"], mix.inputs[1])
        links.new(shader.outputs[0], mix.inputs[2])
        links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        links.new(shader.outputs[0], out.inputs["Surface"])
    return material


# ---------------------------------------------------------------------------
# Labels, guides and rulers (all real geometry, so no image library is needed)
# ---------------------------------------------------------------------------

def add_label(scene, text, location, size=0.09, align='CENTER', colour=TEXT_COLOUR, facing='FRONT',
              rotation=None):
    """Text that faces a camera in front of the scene (FRONT) or above it (TOP)."""
    curve = bpy.data.curves.new("Label", 'FONT')
    curve.body = text
    curve.size = size
    curve.align_x = align
    curve.align_y = 'CENTER'
    obj = bpy.data.objects.new("Label", curve)
    obj.location = location
    if rotation is not None:
        obj.rotation_euler = rotation
    elif facing == 'FRONT':
        obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    obj.data.materials.append(flat_material("PV_Text_%02d%02d%02d" % tuple(int(c * 99) for c in colour), colour))
    obj.visible_shadow = False
    scene.collection.objects.link(obj)
    return obj


def add_box(scene, name, centre, size, colour, emission=True):
    mesh = bpy.data.meshes.new(name)
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    verts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = centre
    key = "PV_%s_%02d%02d%02d" % ("E" if emission else "D", int(colour[0] * 99), int(colour[1] * 99), int(colour[2] * 99))
    mesh.materials.append(flat_material(key, colour, emission))
    obj.visible_shadow = False
    scene.collection.objects.link(obj)
    return obj


def add_height_ruler(scene, x, y, height_cm=180, label_side=-1):
    """A vertical ruler with a tick every 10 cm and numbers every 50 cm, plus the top."""
    add_box(scene, "RulerBar", (x, y, height_cm / 200.0), (0.012, 0.004, height_cm / 100.0), GUIDE_COLOUR)
    for cm in range(0, height_cm + 1, 10):
        major = (cm % 50 == 0) or cm == height_cm
        length = 0.10 if major else 0.05
        add_box(scene, "RulerTick", (x + label_side * length / 2, y, cm / 100.0), (length, 0.004, 0.008 if major else 0.005),
                GUIDE_COLOUR)
        if major:
            text = "%d cm" % cm
            add_label(scene, text, (x + label_side * 0.14, y, cm / 100.0), size=0.085,
                      align='RIGHT' if label_side < 0 else 'LEFT')


def add_level_line(scene, x_from, x_to, y, z, thickness=0.004, colour=GUIDE_COLOUR):
    add_box(scene, "LevelLine", ((x_from + x_to) / 2, y, z), (x_to - x_from, 0.003, thickness), colour)


# ---------------------------------------------------------------------------
# Copies of the mannequin in a pose
# ---------------------------------------------------------------------------

def posed_copy(scene, source_scene, arm_obj, mesh_obj, action, frame, name, location=(0, 0, 0), turn_deg=0.0,
               material=None):
    """Freeze the mesh in the pose of `action` at `frame` and put the copy into `scene`.

    action None means the rest pose. The copy is plain geometry with no armature.
    """
    make_scene_active(source_scene)
    if action is None:
        arm_obj.data.pose_position = 'REST'
    else:
        arm_obj.data.pose_position = 'POSE'
        channelbag = find_action_channelbag(action, arm_obj)
        reset_pose_to_rest(arm_obj)      # unkeyed channels must not keep the pose of another clip
        assign_action(arm_obj, action, channelbag.slot)
        source_scene.frame_set(frame)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = mesh_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
    mesh.name = name
    arm_obj.data.pose_position = 'POSE'
    if material is not None:
        mesh.materials.clear()
        mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, math.radians(turn_deg))
    scene.collection.objects.link(obj)
    make_scene_active(scene)
    return obj


def posed_bone_matrices(source_scene, arm_obj, action, frame):
    """Armature-space matrices and lengths of all bones in a pose (rest pose if action is None)."""
    make_scene_active(source_scene)
    if action is None:
        result = {b.name: (b.matrix_local.copy(), b.length) for b in arm_obj.data.bones}
    else:
        channelbag = find_action_channelbag(action, arm_obj)
        reset_pose_to_rest(arm_obj)
        assign_action(arm_obj, action, channelbag.slot)
        source_scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = arm_obj.evaluated_get(depsgraph)
        result = {pb.name: (pb.matrix.copy(), pb.bone.length) for pb in evaluated.pose.bones}
    return result


def add_bone_shapes(scene, bone_matrices, transform, name="Bones", scale=1.0):
    """Draw each bone as a slim octahedron from its head to its tail."""
    verts, faces, mats = [], [], []
    for bone_name, (matrix, length) in bone_matrices.items():
        width = max(0.012, min(0.03, 0.09 * length)) * scale
        local = [(0, 0, 0), (width, 0.12 * length, width), (width, 0.12 * length, -width),
                 (-width, 0.12 * length, -width), (-width, 0.12 * length, width), (0, length, 0)]
        base = len(verts)
        for point in local:
            verts.append(tuple(transform @ (matrix @ Vector(point))))
        for a, b, c in ((0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4), (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1)):
            faces.append((base + a, base + b, base + c))
            mats.append(1 if bone_name == rules.ROOT_BONE else 0)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(flat_material("PV_Bone", BONE_COLOUR))
    mesh.materials.append(flat_material("PV_RootBone", ROOT_COLOUR))
    mesh.polygons.foreach_set("material_index", mats)
    obj = bpy.data.objects.new(name, mesh)
    obj.visible_shadow = False
    scene.collection.objects.link(obj)
    return obj


def add_bone_axes(scene, bone_matrices, transform, length=0.07, thickness=0.007, name="BoneAxes"):
    """Draw the local X (red), Y (green) and Z (blue) axis of every bone at its head."""
    verts, faces, mats = [], [], []
    for _bone_name, (matrix, _length) in bone_matrices.items():
        for mat_index, axis in enumerate("XYZ"):
            direction = Vector((1, 0, 0)) if axis == "X" else Vector((0, 1, 0)) if axis == "Y" else Vector((0, 0, 1))
            side_a = Vector((0, 1, 0)) if axis == "X" else Vector((0, 0, 1)) if axis == "Y" else Vector((1, 0, 0))
            side_b = direction.cross(side_a)
            base = len(verts)
            for end in (0.0, length):
                for sa, sb in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
                    point = direction * end + side_a * (sa * thickness / 2) + side_b * (sb * thickness / 2)
                    verts.append(tuple(transform @ (matrix @ point)))
            for quad in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
                faces.append(tuple(base + i for i in quad))
                mats.append(mat_index)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for axis in "XYZ":
        mesh.materials.append(flat_material("PV_Axis" + axis, AXIS_COLOURS[axis]))
    mesh.polygons.foreach_set("material_index", mats)
    obj = bpy.data.objects.new(name, mesh)
    obj.visible_shadow = False
    scene.collection.objects.link(obj)
    return obj


def placement(location, turn_deg):
    return Matrix.Translation(Vector(location)) @ Matrix.Rotation(math.radians(turn_deg), 4, 'Z')


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_to(scene, path):
    """Render the scene to a JPEG and keep it under the size limit."""
    make_scene_active(scene)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    quality = scene.render.image_settings.quality
    while os.path.getsize(path) > MAX_BYTES and quality > 50:
        quality -= 8
        image = bpy.data.images.load(path)
        scene.render.image_settings.quality = quality
        image.save_render(path, scene=scene)
        bpy.data.images.remove(image)
    return os.path.getsize(path)


# ---------------------------------------------------------------------------
# The images
# ---------------------------------------------------------------------------

def image_turnaround(ctx):
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    scene = new_studio_scene("PV_Turnaround", ctx["samples"])
    add_sun(scene)
    views = [("FRONT", 0.0, 0.0), ("LEFT SIDE", -90.0, 1.45), ("BACK", 180.0, 2.90), ("THREE-QUARTER", -35.0, 4.90)]
    for label, turn, x in views:
        posed_copy(scene, source, arm_obj, mesh_obj, None, 0, "View_" + label, (x, 0, 0), turn)
        add_label(scene, label, (x, 0, -0.14), size=0.10)
    left, right = -1.72, 5.86
    add_height_ruler(scene, -1.12, 0.0)
    add_level_line(scene, -1.12, right, 0.6, 0.0)
    add_level_line(scene, -1.12, right, 0.6, 1.80, thickness=0.003)
    add_label(scene, "Placeholder mannequin (pipeline test asset, not a game character).  Rest pose: T-pose.  "
                     "Blue hand and toes = its LEFT, orange = its RIGHT.",
              ((left + right) / 2, 0, 2.03), size=0.085)
    width = right - left
    resolution = (1600, 520)
    height = width * resolution[1] / resolution[0]
    top = 2.16
    add_ortho_camera(scene, ((left + right) / 2, -20.0, top - height / 2), ((left + right) / 2, 0.0, top - height / 2),
                     width, resolution)
    return scene


def _ghost_material():
    return flat_material("PV_Ghost", (0.55, 0.55, 0.55), emission=False, alpha=0.30)


def _leader(scene, start, end, thickness=0.004):
    """A thin horizontal or vertical guide line between two points of the front plane."""
    (x0, z0), (x1, z1) = start, end
    add_box(scene, "Leader", ((x0 + x1) / 2, -0.6, (z0 + z1) / 2),
            (max(abs(x1 - x0), thickness), 0.002, max(abs(z1 - z0), thickness)), GUIDE_COLOUR)


def image_skeleton(ctx):
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    scene = new_studio_scene("PV_Skeleton", ctx["samples"])
    add_sun(scene)
    rest = posed_bone_matrices(source, arm_obj, None, 0)
    views = [("FRONT (character faces the camera)", 0.0, 0.0), ("LEFT SIDE (character faces left)", -90.0, 2.75)]
    for label, turn, x in views:
        ghost = posed_copy(scene, source, arm_obj, mesh_obj, None, 0, "Ghost", (x, 0, 0), turn, _ghost_material())
        ghost.visible_shadow = False
        add_bone_shapes(scene, rest, placement((x, -0.5, 0), turn))
        add_bone_axes(scene, rest, placement((x, -0.55, 0), turn))
        add_label(scene, label, (x, 0, -0.16), size=0.085)

    # Names: the centre bones and the character's left side (the right side mirrors it with _r).
    heads = {name: matrix.translation for name, (matrix, _length) in rest.items()}
    centre = [("head", 1.70), ("neck_01", 1.56), ("spine_03", 1.33), ("spine_02", 1.24), ("spine_01", 1.12),
              ("pelvis", 1.01)]
    for name, z in centre:      # heights chosen to stay clear of the arm
        _leader(scene, (-0.42, z), (-0.03, z))
        add_label(scene, name, (-0.45, 0, z), size=0.062, align='RIGHT')
    arm = [("clavicle_l", 0.115, 1.86), ("upperarm_l", 0.34, 1.76), ("lowerarm_l", 0.61, 1.86), ("hand_l", 0.835, 1.76)]
    for name, x, label_z in arm:
        _leader(scene, (x, 1.47), (x, label_z - 0.05))
        add_label(scene, name, (x, 0, label_z), size=0.062)
    leg = [("thigh_l", 0.72), ("calf_l", 0.30), ("foot_l", 0.10), ("ball_l", 0.02)]
    for name, z in leg:
        x = heads[name].x
        _leader(scene, (x + 0.07, z), (0.50, z))
        add_label(scene, name, (0.53, 0, z), size=0.062, align='LEFT')
    _leader(scene, (-0.42, 0.0), (-0.02, 0.0))
    add_label(scene, "root (at the origin)", (-0.45, 0, 0.0), size=0.062, align='RIGHT', colour=ROOT_COLOUR)

    left, right = -1.45, 4.05
    add_height_ruler(scene, 3.50, 0.0, label_side=1)
    add_label(scene, "TEST skeleton of the placeholder mannequin: 23 deform bones under one root.  Not the game's skeleton.",
              ((left + right) / 2, 0, 2.17), size=0.08)
    add_label(scene, "Bone axes at each joint:  red = X,  green = Y (along the bone),  blue = Z (to the front; up for feet and toes).  "
                     "Names shown for the centre and the left side; the right side ends in _r.",
              ((left + right) / 2, 0, 2.04), size=0.062)
    width = right - left
    resolution = (1600, 760)
    height = width * resolution[1] / resolution[0]
    top = 2.27
    add_ortho_camera(scene, ((left + right) / 2, -20.0, top - height / 2), ((left + right) / 2, 0.0, top - height / 2),
                     width, resolution)
    return scene


def image_limb_sweep(ctx):
    import textwrap
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    action = ctx["actions"][mannequin.CLIP_LIMB_SWEEP]
    scene = new_studio_scene("PV_LimbSweep", ctx["samples"])
    add_sun(scene)
    columns, cell, row_height = 4, 1.95, 3.05
    beats = list(zip(mannequin.sweep_frames(), mannequin.SWEEP_BEATS))
    for index, ((label, _start, peak, _end), beat) in enumerate(beats):
        column, row = index % columns, index // columns
        x, z = column * cell, -row * row_height
        posed_copy(scene, source, arm_obj, mesh_obj, action, peak, "Beat_" + label, (x, 0, z), -38.0)
        add_level_line(scene, x - 0.8, x + 0.8, 0.9, z)
        add_label(scene, "%d  %s  (frame %d)" % (index + 1, label, peak), (x, 0, z - 0.15), size=0.10)
        add_label(scene, "\n".join(textwrap.wrap(beat[1], 36)), (x, 0, z - 0.40), size=0.075, colour=(0.15, 0.15, 0.15))
    left, right = -cell / 2 - 0.05, (columns - 0.5) * cell + 0.05
    top = 2.92
    add_label(scene, "Limb-sweep test clip: the peak of each of its 12 beats, seen three-quarter from the front.",
              ((left + right) / 2, 0, 2.74), size=0.10)
    add_label(scene, "After import into Unreal every pose must look like this; a twisted or mirrored limb shows here first.",
              ((left + right) / 2, 0, 2.58), size=0.085)
    width = right - left
    rows = (len(beats) + columns - 1) // columns
    height = top + (rows - 1) * row_height + 0.72
    resolution = (1600, int(round(1600 * height / width)))
    add_ortho_camera(scene, ((left + right) / 2, -30.0, top - height / 2), ((left + right) / 2, 0.0, top - height / 2),
                     width, resolution)
    return scene


def image_ready_idle(ctx):
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    action = ctx["actions"][mannequin.CLIP_READY_IDLE]
    scene = new_studio_scene("PV_ReadyIdle", ctx["samples"])
    add_sun(scene)
    views = [("FRONT", 0.0, 0.0), ("LEFT SIDE", -90.0, 1.35), ("THREE-QUARTER", -35.0, 2.75),
             ("BACK THREE-QUARTER", -145.0, 4.20)]
    for label, turn, x in views:
        posed_copy(scene, source, arm_obj, mesh_obj, action, 0, "Idle_" + label, (x, 0, 0), turn)
        add_label(scene, label, (x, 0, -0.14), size=0.09)
    left, right = -1.50, 5.05
    add_height_ruler(scene, -0.95, 0.0)
    add_level_line(scene, -0.95, right, 0.6, 0.0)
    add_level_line(scene, -0.95, right, 0.6, 1.80, thickness=0.003)
    add_label(scene, "Ready-idle test clip, frame 0 of 60 (a 2-second loop with a slow breath).  A neutral, symmetric ready pose: "
                     "a pipeline test, not production animation.",
              ((left + right) / 2, 0, 2.02), size=0.075)
    width = right - left
    resolution = (1600, 590)
    height = width * resolution[1] / resolution[0]
    top = 2.14
    add_ortho_camera(scene, ((left + right) / 2, -20.0, top - height / 2), ((left + right) / 2, 0.0, top - height / 2),
                     width, resolution)
    return scene


def image_root_motion(ctx):
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    action = ctx["actions"][mannequin.CLIP_ROOT_MOTION]
    scene = new_studio_scene("PV_RootMotion", ctx["samples"])
    add_sun(scene)
    start, end = mannequin.ROOT_MOTION_FRAMES
    # The clip moves the root along the character's front (-Y). Each copy is turned a quarter
    # turn so that this direction runs to the right of the picture.
    for frame in (start, (start + end) // 2, end):
        posed_copy(scene, source, arm_obj, mesh_obj, action, frame, "Root_%02d" % frame, (0, 0, 0), 90.0)
        bones = posed_bone_matrices(source, arm_obj, action, frame)
        root_x = -bones[rules.ROOT_BONE][0].translation.y
        add_box(scene, "RootMark", (root_x, -0.5, -0.045), (0.035, 0.01, 0.09), ROOT_COLOUR)
        add_label(scene, "frame %d" % frame, (root_x, 0, 2.02), size=0.10)
        add_label(scene, "root at %d cm" % round(root_x * 100), (root_x, 0, 1.90), size=0.085, colour=ROOT_COLOUR)
    # Floor ruler: a tick every 10 cm, a number every 50 cm.
    add_box(scene, "FloorBar", (1.5, -0.5, 0.0), (3.0, 0.004, 0.012), GUIDE_COLOUR)
    for cm in range(0, 301, 10):
        major = cm % 50 == 0
        add_box(scene, "FloorTick", (cm / 100.0, -0.5, -0.05 if major else -0.025),
                (0.008 if major else 0.005, 0.004, 0.10 if major else 0.05), GUIDE_COLOUR)
        if major:
            add_label(scene, "%d cm" % cm, (cm / 100.0, 0, -0.17), size=0.085)
    left, right = -0.95, 3.95
    add_label(scene, "Root-motion test clip: in 30 frames (1 second at 30 frames per second) the root bone travels exactly 300 cm "
                     "straight ahead at constant speed.",
              ((left + right) / 2, 0, 2.30), size=0.075)
    add_label(scene, "Side view; the character faces right.  In Unreal the capsule must end 300 units from where it started.",
              ((left + right) / 2, 0, 2.18), size=0.075)
    width = right - left
    resolution = (1600, 880)
    height = width * resolution[1] / resolution[0]
    top = 2.40
    add_ortho_camera(scene, ((left + right) / 2, -20.0, top - height / 2), ((left + right) / 2, 0.0, top - height / 2),
                     width, resolution)
    return scene


def image_distance_read(ctx):
    arm_obj, mesh_obj, source = ctx["arm"], ctx["mesh"], ctx["source_scene"]
    idle = ctx["actions"][mannequin.CLIP_READY_IDLE]
    sweep = ctx["actions"][mannequin.CLIP_LIMB_SWEEP]
    scene = new_studio_scene("PV_Distance", ctx["samples"], background=0.74)
    add_sun(scene, direction_deg=(50.0, 0.0, 150.0), strength=2.8)
    # Floor with a line every metre along the view and a number every 2 m.
    floor = add_box(scene, "Floor", (0, -10, -0.01), (40, 60, 0.02), (0.62, 0.62, 0.62), emission=False)
    floor.visible_shadow = True
    for metre in range(0, 21):
        add_box(scene, "MetreLine", (0, -metre, 0.002), (11.0, 0.02 if metre % 2 else 0.035, 0.004), (0.36, 0.36, 0.36))
        if 4 <= metre <= 12 and metre % 2 == 0:
            # Numbers lie on the floor, on the right of the picture, and grow with distance so they stay readable.
            add_label(scene, "%d m" % metre, (-2.9 - 0.34 * metre, -metre + 0.45, 0.02), size=0.30 + 0.05 * metre,
                      rotation=(0.0, 0.0, math.pi), colour=(0.12, 0.12, 0.12))
    # Near: the player's own character, seen from behind its right shoulder (its right is -X).
    posed_copy(scene, source, arm_obj, mesh_obj, idle, 0, "Near", (0, 0, 0), 0.0)
    # Far: 12 m ahead, one facing the camera in the ready pose, one side-on with its arms forward.
    posed_copy(scene, source, arm_obj, mesh_obj, idle, 0, "FarReady", (1.3, -12, 0), 180.0)
    peak_arms_forward = mannequin.sweep_frames()[0][2]
    posed_copy(scene, source, arm_obj, mesh_obj, sweep, peak_arms_forward, "FarSide", (-1.5, -12, 0), 90.0)
    posed_copy(scene, source, arm_obj, mesh_obj, None, 0, "MidTPose", (-2.5, -6, 0), 180.0)
    text_rotation = (math.radians(90.0), 0.0, math.pi)
    add_label(scene, "12 m, facing us", (1.3, -12, 2.2), size=0.26, rotation=text_rotation)
    add_label(scene, "12 m, side-on", (-1.5, -12, 2.2), size=0.26, rotation=text_rotation)
    add_label(scene, "6 m, T-pose", (-2.5, -6, 2.05), size=0.16, rotation=text_rotation)
    add_label(scene, "How the placeholder mannequin reads at fighting distance.", (-0.4, -32, 12.6), size=1.25,
              rotation=text_rotation)
    add_label(scene, "View from behind the near one's right shoulder; floor lines are 1 m apart.", (-0.4, -32, 10.9),
              size=1.05, rotation=text_rotation)
    add_perspective_camera(scene, (-0.62, 2.35, 1.72), (-0.25, -12.0, 1.05), 22.0, (1600, 900))
    return scene


IMAGES = {
    "mannequin_turnaround": image_turnaround,
    "mannequin_skeleton": image_skeleton,
    "limb_sweep_strip": image_limb_sweep,
    "ready_idle": image_ready_idle,
    "root_motion": image_root_motion,
    "distance_read": image_distance_read,
}


def main():
    parser = argparse.ArgumentParser(prog="render_previews.py", description=__doc__.split("\n")[0])
    parser.add_argument("--only", nargs="*", default=None, help="image names to render (default: all)")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--out", default=None)
    parser.add_argument("--blend", default=None, help="mannequin .blend (default: Art/Source/Characters)")
    args = parser.parse_args(cli.script_args())

    paths = cli.default_paths()
    blend = os.path.abspath(args.blend or os.path.join(paths["source"], mannequin.BLEND_NAME))
    out_dir = os.path.abspath(args.out or paths["previews"])
    if not os.path.exists(blend):
        print("ERROR: %s not found. Run build_test_mannequin.py first." % cli.display_path(blend))
        cli.finish(1)
    names = args.only or list(IMAGES)
    unknown = [n for n in names if n not in IMAGES]
    if unknown:
        print("ERROR: unknown image name(s): %s. Known: %s" % (", ".join(unknown), ", ".join(IMAGES)))
        cli.finish(1)

    for name in names:
        arm_obj, mesh_obj = open_mannequin(blend)
        ctx = {"arm": arm_obj, "mesh": mesh_obj, "source_scene": bpy.context.scene, "samples": args.samples,
               "actions": {a.name: a for a in bpy.data.actions}}
        scene = IMAGES[name](ctx)
        path = os.path.join(out_dir, name + ".jpg")
        size = render_to(scene, path)
        print("Rendered %s (%d x %d, %d KB)" % (cli.display_path(path), scene.render.resolution_x,
                                               scene.render.resolution_y, size // 1024))


if __name__ == "__main__":
    main()
