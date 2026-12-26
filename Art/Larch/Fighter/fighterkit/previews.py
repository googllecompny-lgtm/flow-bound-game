"""The pictures in docs/art/previews/larch/. Every one is rendered from the exported textures and the baked poses."""

import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import character, look, paths, rig as rigging, sheet, studio
from .mesh import PANEL, Mesh

LIMIT = 690 * 1024


def posed(person, poses, name, frame, place=(0, 0), turn=0.0, mesh=None):
    """A copy of the character in one frame of a clip, as an object in the open scene."""
    fig = person.fig
    m, order = mesh or person.mesh()
    pose = poses[name][frame]
    v = rigging.skin(m.v, m.w, fig.rig, pose)
    data = bpy.data.meshes.new("Posed")
    data.from_pydata(v.tolist(), [], [tuple(int(i) for i in f if i >= 0) for f in m.f])
    data.uv_layers.new(name="UVMap").data.foreach_set("uv", m.uv[m.f >= 0].ravel())
    for k in order:
        data.materials.append(bpy.data.materials[character.slot_name(person.which, k)])
    data.polygons.foreach_set("material_index", m.mat.astype(np.int32))
    data.polygons.foreach_set("use_smooth", np.ones(len(m.f), dtype=bool))
    data.update()
    soft = m.data["soft"] > 0.5
    if soft.any():
        posed_mesh = Mesh(v, m.f)
        normals = posed_mesh.normals()
        head = pose[fig.rig.index["head"]] @ fig.rig.rest_inv[fig.rig.index["head"]]
        centre = head[:3, :3] @ np.array([0.0, -0.045, 1.725]) + head[:3, 3]
        away = v[soft] - centre
        normals[soft] = away / np.linalg.norm(away, axis=1, keepdims=True)
        data.normals_split_custom_set_from_vertices(normals.tolist())
    obj = bpy.data.objects.new("Posed", data)
    obj.location = (place[0], place[1], 0)
    obj.rotation_euler = (0, 0, math.radians(turn))
    bpy.context.scene.collection.objects.link(obj)
    return obj


def ground(scene):
    """Dark, slightly uneven floor that catches the low light."""
    mat = bpy.data.materials.get("Floor")
    tree = mat.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    noise_ = tree.nodes.new("ShaderNodeTexNoise")
    noise_.inputs["Scale"].default_value = 90
    noise_.inputs["Detail"].default_value = 8
    coords = tree.nodes.new("ShaderNodeTexCoord")
    tree.links.new(coords.outputs["Object"], noise_.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.004
    tree.links.new(noise_.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])


def stage(sun_from=(-0.72, -0.62, 0.40), strength=4.6, sky=0.50):
    scene = studio.reset()
    studio.late_afternoon(scene, sun_from=sun_from, strength=strength, sky=sky, ground=(0.030, 0.028, 0.027))
    ground(scene)
    return scene


def finish(scene, name, width, height, samples, log):
    target = os.path.join(paths.ensure(paths.PREVIEWS), name)
    studio.cycles(scene, width, height, samples)
    studio.render(scene, target, 92)
    shrink(target)
    log("  %s: %d KB" % (name, os.path.getsize(target) // 1024))


def shrink(path):
    try:
        from PIL import Image
    except ImportError:
        return
    quality = 92
    while os.path.getsize(path) > LIMIT and quality > 40:
        picture = Image.open(path).convert("RGB")
        picture.load()
        quality -= 6
        picture.save(path, quality=quality, optimize=True)


def full(person, poses, side, name, log):
    scene = stage()
    look.dress(person.which, side)
    meshes = person.mesh()
    posed(person, poses, "MenuIdle", 0, (-0.62, 0.0), 0, meshes)
    posed(person, poses, "Idle", 10, (0.72, 0.25), 178, meshes)
    studio.camera(scene, (-1.55, -6.2, 1.38), (0.03, 0, 0.93), lens=72)
    finish(scene, name, 1500, 1500, 96, log)


def face_detail(people, poses, log):
    scene = stage(sun_from=(-0.62, -0.80, 0.36), strength=4.0, sky=0.55)
    look.dress("A", "one")
    look.dress("B", "two")
    posed(people["A"], poses, "MenuIdle", 40, (-0.36, 0.0), 14)
    posed(people["B"], poses, "MenuIdle", 110, (0.36, 0.05), -16)
    studio.camera(scene, (-0.05, -2.35, 1.66), (0.0, 0, 1.575), lens=78)
    finish(scene, "fighter_face_detail.jpg", 1920, 1080, 128, log)


def key_frame(clips, name, fallback):
    for c in clips:
        if c.name == name:
            return int(round((c.key if c.key else fallback) * 30))
    return 0


def pose_sheet(people, poses, clips, log):
    """Eight important poses with the real textures."""
    wanted = [("Idle", 0), ("RunF", 5), ("Throw", key_frame(clips, "Throw", 0)), ("CallLoop", 10), ("GuardLoop", 0),
              ("Triangle", key_frame(clips, "Triangle", 0)), ("HitHeavy", 4), ("Knockout", len(poses["Knockout"]) - 1)]
    scene = stage(sun_from=(-0.70, -0.55, 0.62), sky=0.75)
    look.dress("A", "one")
    look.dress("B", "two")
    meshes = {k: p.mesh() for k, p in people.items()}
    direction = Vector((-0.62, -1.0, 0.16)).normalized()
    right = Vector((0, 0, 1)).cross(direction).normalized()
    up = direction.cross(right).normalized()
    labels = []
    floor = bpy.data.objects["Floor"]
    floor.hide_render = True
    size = (480, 520)
    metres = (2.12, 2.12 * size[1] / size[0])
    tile = bpy.data.materials["Floor"]
    for i, (name, frame) in enumerate(wanted):
        which = "AB"[i % 2]
        obj = posed(people[which], poses, name, frame, mesh=meshes[which])
        shift = right * ((i % 4 - 1.5) * metres[0]) + up * ((0.5 - i // 4) * metres[1])
        obj.location = shift
        plate = studio.mesh_object("plate", [(-0.95, -0.95, 0), (0.95, -0.95, 0), (0.95, 0.95, 0), (-0.95, 0.95, 0)], [(0, 1, 2, 3)], scene, False)
        plate.location = shift
        plate.data.materials.append(tile)
        labels.append((i % 4 * size[0] + 14, i // 4 * size[1] + 10, "%s, frame %d" % (name, frame), 20))
    centre = up * (metres[1] * 0.405)
    cam = studio.camera(scene, centre + direction * 30, centre, ortho=4 * metres[0])
    matrix = Matrix((right, up, direction)).transposed().to_4x4()
    matrix.translation = centre + direction * 30
    cam.matrix_world = matrix
    target = os.path.join(paths.ensure(paths.PREVIEWS), "fighter_poses.jpg")
    studio.cycles(scene, 1920, size[1] * 2, 48)
    studio.render(scene, target, 92)
    sheet._label(target, labels, 90)
    shrink(target)
    log("  fighter_poses.jpg: %d KB" % (os.path.getsize(target) // 1024))


def light_mesh(person, ratio):
    """A cheap version of the character for the film strips: few triangles, one colour per part."""
    from .reduce import reduce
    from .rig import limit_weights
    out = []
    for slot, m in person.slots.items():
        if slot == "Hair" and len(m.f) > 6000:
            m = m.keep_faces(np.arange(len(m.f)) % 2 == 0)
        elif len(m.f) > 3000:
            m = reduce(m, ratio)
        number = m.mat % PANEL
        for k in np.unique(number):
            piece = m.keep_faces(number == k)
            colour = person.parts[int(k)]["colour"]
            colour = look.SIDES["one" if person.which == "A" else "two"] if slot == "Side" else tuple(min(1.0, c * 1.7) for c in colour)
            out.append((piece, limit_weights(piece.w), "%s%d" % (person.which, int(k)), colour))
    return out


def strips(people, poses, clips, log):
    """Every clip as a row of six frames, on two sheets, outfits A and B in turn."""
    columns = 6
    parts = {k: light_mesh(p, 0.10) for k, p in people.items()}
    rig = next(iter(people.values())).fig.rig
    half = (len(clips) + 1) // 2

    def colours(_scene):
        return {name: studio.plain_material(name, colour, 0.75) for group in parts.values() for _m, _w, name, colour in group}
    for number, group in enumerate((clips[:half], clips[half:])):
        rows = []
        for i, clip in enumerate(group):
            which = "AB"[i % 2]
            last = clip.frames
            frames = sorted({int(round(f)) for f in np.linspace(0, last * (columns - 1) / columns if clip.loop else last, columns)})
            if clip.key:
                key = int(round(clip.key * 30))
                nearest = min(range(1, len(frames) - 1), key=lambda j: abs(frames[j] - key))
                frames[nearest] = key
            cells = []
            for f in sorted(set(frames)):
                p = poses[clip.name][f]
                figure_ = [(rigging.skin(m.v, w, rig, p), [tuple(int(q) for q in face if q >= 0) for face in m.f], name)
                           for m, w, name, _c in parts[which]]
                mark = " *" if clip.key and f == int(round(clip.key * 30)) else ""
                cells.append(("%s %d%s" % (clip.name, f, mark), figure_))
            cells += [None] * (columns - len(cells))
            rows.append(cells)
        if len(rows) % 2:
            rows.append([None] * columns)
        flat = [c for r in rows for c in r]
        target = os.path.join(paths.ensure(paths.PREVIEWS), "fighter_anims_%d.jpg" % (number + 1))
        sheet.grid(flat, target, columns * 2, (160, 178), (2.05, 2.05 * 178 / 160), 8, materials=colours, title_size=12)
        shrink(target)
        log("  %s: %d KB, %d clips" % (os.path.basename(target), os.path.getsize(target) // 1024, len(group)))


def make(fig, load_person, log=print, only=None):
    from . import clips as library
    poses = np.load(os.path.join(paths.SOURCE, "cache", "poses.npz"))
    poses = {k: poses[k] for k in poses.files}
    people = {k: load_person(fig, k) for k in "AB"}
    clips = library.all_clips()
    jobs = {"a": lambda: full(people["A"], poses, "one", "fighter_a.jpg", log), "b": lambda: full(people["B"], poses, "two", "fighter_b.jpg", log),
            "face": lambda: face_detail(people, poses, log), "poses": lambda: pose_sheet(people, poses, clips, log),
            "strips": lambda: strips(people, poses, clips, log)}
    for name, job in jobs.items():
        if only is None or name in only:
            job()
