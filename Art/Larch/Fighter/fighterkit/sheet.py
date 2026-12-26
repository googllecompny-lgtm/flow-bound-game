"""Contact sheets: many posed copies of a skinned mesh in one picture, for checking poses and clips."""

import os

import bpy
import numpy as np

from . import studio


def _label(path, labels, quality=88):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:                          # a normal Blender has no Pillow: the picture stays without labels
        return
    image = Image.open(path).convert("RGB")
    draw = ImageDraw.Draw(image)
    for x, y, text, size in labels:
        try:
            font = ImageFont.load_default(size)
        except TypeError:
            font = ImageFont.load_default()
        draw.text((x, y), text, fill=(235, 232, 225), font=font, stroke_width=2, stroke_fill=(20, 20, 20))
    image.save(path, quality=quality)


def grid(cells, path, columns, cell_px=(200, 260), cell_m=(1.7, 2.2), samples=12, view=(-0.75, -1.0, 0.18), threads=2,
         materials=None, title_size=13, quality=88):
    """cells: list of (label, [(verts, faces, material name, uvs or None)]) or None for an empty cell.

    One orthographic picture; the characters stand on a grid that faces the camera."""
    from mathutils import Matrix, Vector
    scene = studio.reset()
    materials = materials(scene) if callable(materials) else (materials or {})
    default = studio.plain_material("Clay", (0.32, 0.30, 0.28), 0.65)
    direction = Vector(view).normalized()
    right = Vector((0, 0, 1)).cross(direction).normalized()
    up = direction.cross(right).normalized()
    rows = (len(cells) + columns - 1) // columns
    labels = []
    for index, cell in enumerate(cells):
        if cell is None:
            continue
        label, parts = cell
        col, row = index % columns, index // columns
        shift = right * ((col - (columns - 1) / 2) * cell_m[0]) + up * (((rows - 1) / 2 - row) * cell_m[1])
        for part in parts:
            verts, faces, name = part[0], part[1], part[2]
            obj = studio.mesh_object("c", np.asarray(verts), faces, scene)
            obj.location = shift
            obj.data.materials.append(materials.get(name) or default)
        # a small floor tile under each figure
        tile = studio.mesh_object("t", [(-0.8, -0.8, 0), (0.8, -0.8, 0), (0.8, 0.8, 0), (-0.8, 0.8, 0)], [(0, 1, 2, 3)],
                                  scene, False)
        tile.location = shift
        tile.data.materials.append(materials.get("tile") or bpy.data.materials.get("Tile")
                                   or studio.plain_material("Tile", (0.10, 0.10, 0.105), 0.9))
        labels.append((col * cell_px[0] + 6, row * cell_px[1] + 4, label, title_size))
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.46, 0.55, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    scene.world = world
    sun = bpy.data.lights.new("Sun", 'SUN')
    sun.energy = 4.0
    sun.color = (1, 0.88, 0.72)
    sun.angle = 0.05
    obj = bpy.data.objects.new("Sun", sun)
    obj.rotation_euler = Vector((-0.9, -0.35, 0.9)).to_track_quat('Z', 'Y').to_euler()
    scene.collection.objects.link(obj)
    width, height = columns * cell_px[0], rows * cell_px[1]
    studio.cycles(scene, width, height, samples, True, threads)
    scene.cycles.max_bounces = 2
    centre = up * (cell_m[1] * 0.41)
    camera = studio.camera(scene, centre + direction * 40, centre, ortho=max(width, height) / cell_px[0] * cell_m[0])
    matrix = Matrix((right, up, direction)).transposed().to_4x4()
    matrix.translation = centre + direction * 40
    camera.matrix_world = matrix
    studio.render(scene, path, quality)
    _label(os.path.abspath(path), labels, quality)
    return path
