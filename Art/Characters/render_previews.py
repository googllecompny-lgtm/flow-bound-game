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
from charpipe.scene_utils import assign_action, find_action_channelbag, make_scene_active  # noqa: E402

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
    cam.ortho_scale = width_m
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


IMAGES = {
    "mannequin_turnaround": image_turnaround,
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
