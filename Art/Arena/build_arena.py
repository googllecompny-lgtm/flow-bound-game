"""Builds the grey-box arena kit and the arena in Blender, renders previews, exports FBX files.

Reads   arena_kit.json                      (piece sizes, shapes, materials)
        layouts/Arena_Greybox_01.json       (where each piece goes; Unreal space, cm)
        movement_metrics.json               (capsule and camera numbers for the previews)
Writes  Art/Export/Arena/SM_Arena_*.fbx     one file per kit piece, with its UCX_ collision hulls
        Art/Export/Arena/export_report.json what was written and what the checks found
        Art/Source/Arena/Arena_Greybox_01.blend   scenes: the arena, the kit, the contact sheet
        docs/art/previews/arena/*.jpg       overview, top-down map, view at spawn, kit sheet

Run with the bpy module:      python Art/Arena/build_arena.py -- --all
or with a normal Blender:     blender --background --python Art/Arena/build_arena.py -- --all

Options after the "--" marker
    --all                 render every preview, export, save the .blend and verify (the default)
    --render LIST         comma-separated: overview, topdown, spawn, kit, hulls (or "all", "none")
    --export              write the FBX files and the report
    --blend               save the .blend
    --verify              re-import two FBX files into an empty scene and compare sizes and names
    --samples N           Cycles samples per pixel (default 32)
    --quick               half resolution and 8 samples, for a fast look
    --layout PATH, --kit PATH, --metrics PATH    other input files
    --preview-dir PATH    write the previews somewhere else (for trying things out)

Everything is rebuilt from the JSON files on every run and existing outputs are overwritten.
There is nothing random in the build. Rendering uses Cycles on the CPU with 2 threads; EEVEE
and Workbench are never selected, because they need a graphics card.

Spaces: the JSON files are in Unreal space (cm, +X forward, +Y right, +Z up). The Blender scene
is in metres, and an Unreal point (x, y, z) is the Blender point (x/100, -y/100, z/100).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys

import bpy  # must come before bmesh and mathutils when Blender runs as a Python module
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import arena_layout as al  # noqa: E402
import arena_metrics as am  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT_DIR = os.path.join(REPO, "Art", "Export", "Arena")
SOURCE_DIR = os.path.join(REPO, "Art", "Source", "Arena")
PREVIEW_DIR = os.path.join(REPO, "docs", "art", "previews", "arena")

UV_NAME = "UVMap"  # channel 0: 1 UV unit = 1 m, for tiling grey-box textures
LIGHTMAP_NAME = "UVLightmap"  # channel 1: every face has its own place in the 0..1 square
LIGHTMAP_TEXELS = 64  # the padding between lightmap charts is 2 texels at this resolution
FIGURE_HEIGHT = 1.80  # metres; the scale figure in the previews
SUN_DEFAULT = (60.0, 105.0)  # elevation and compass direction of the preview sun, degrees

# The FBX options, in one place. See Art/Arena/README.md for the reasons.
FBX_OPTIONS = dict(
    object_types={"MESH"},
    global_scale=1.0,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_NONE",
    bake_space_transform=True,  # vertices are written in cm with Y up; objects keep scale 1, rotation 0
    axis_forward="-Z",
    axis_up="Y",
    mesh_smooth_type="FACE",
    use_mesh_modifiers=False,
    use_tspace=False,
    use_custom_props=False,
    bake_anim=False,
    path_mode="AUTO",
)


# ---------------------------------------------------------------------------- shapes
#
# A shape is a dictionary: "verts" (Unreal-space cm, pivot at the bottom centre), "faces"
# (each a dictionary with "v": vertex indices, optional "chart": faces with the same chart lie
# in one plane and are unwrapped together, optional "uv": explicit unwrap in cm per vertex index,
# optional "smooth": True), and "hull": the points of the collision hull, or None.


def _box_points(sx: float, sy: float, sz: float) -> list[tuple[float, float, float]]:
    hx, hy = sx / 2.0, sy / 2.0
    return [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, -hy, sz), (hx, -hy, sz), (hx, hy, sz), (-hx, hy, sz)]


def shape_box(piece: dict) -> dict:
    verts = _box_points(piece["SizeX"], piece["SizeY"], piece["SizeZ"])
    quads = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return {"verts": verts, "faces": [{"v": q} for q in quads], "hull": list(verts)}


def shape_ramp(piece: dict) -> dict:
    """A wedge that rises along +X: height 0 at x = -SizeX/2, SizeZ at x = +SizeX/2."""
    hx, hy, sz = piece["SizeX"] / 2.0, piece["SizeY"] / 2.0, piece["SizeZ"]
    verts = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (hx, -hy, sz), (hx, hy, sz)]
    faces = [(0, 1, 2, 3), (1, 2, 5, 4), (0, 3, 5, 4), (0, 1, 4), (3, 2, 5)]
    return {"verts": verts, "faces": [{"v": f} for f in faces], "hull": list(verts)}


def shape_steps(piece: dict) -> dict:
    """StepCount equal steps that rise along +X; the top step is level with SizeZ."""
    count = int(piece.get("Build", {}).get("StepCount", 5))
    hx, hy, sz = piece["SizeX"] / 2.0, piece["SizeY"] / 2.0, piece["SizeZ"]
    tread, riser = piece["SizeX"] / count, sz / count
    profile = [(-hx, 0.0)]
    for i in range(count):
        profile.append((-hx + i * tread, (i + 1) * riser))
        profile.append((-hx + (i + 1) * tread, (i + 1) * riser))
    verts = [(x, -hy, z) for x, z in profile] + [(x, hy, z) for x, z in profile]
    n = len(profile)
    back_low = len(verts)
    verts += [(hx, -hy, 0.0), (hx, hy, 0.0)]
    faces = []
    for k in range(n - 1):  # risers and treads
        faces.append({"v": (k, k + 1, n + k + 1, n + k)})
    faces.append({"v": (0, back_low, back_low + 1, n)})  # bottom
    faces.append({"v": (n - 1, back_low, back_low + 1, 2 * n - 1)})  # back
    for k in range(n - 1):  # the two sides, as fans from the bottom back corner
        faces.append({"v": (back_low, k, k + 1), "chart": "side-"})
        faces.append({"v": (back_low + 1, n + k, n + k + 1), "chart": "side+"})
    hull = [(-hx, -hy, 0), (-hx, hy, 0), (hx, -hy, 0), (hx, hy, 0), (hx, -hy, sz), (hx, hy, sz),
            (hx - tread, -hy, sz), (hx - tread, hy, sz), (-hx, -hy, riser), (-hx, hy, riser)]
    return {"verts": verts, "faces": faces, "hull": hull}


def shape_cylinder(piece: dict) -> dict:
    build = piece.get("Build", {})
    segments, hull_segments = int(build.get("Segments", 24)), int(build.get("HullSegments", 12))
    radius, sz = min(piece["SizeX"], piece["SizeY"]) / 2.0, piece["SizeZ"]
    ring = [(radius * math.cos(2 * math.pi * i / segments), radius * math.sin(2 * math.pi * i / segments)) for i in range(segments)]
    verts = [(x, y, 0.0) for x, y in ring] + [(x, y, sz) for x, y in ring]
    faces = [{"v": tuple(range(segments))}, {"v": tuple(range(segments, 2 * segments))}]
    arc = 2 * math.pi * radius / segments
    for i in range(segments):
        j = (i + 1) % segments
        faces.append({"v": (i, j, segments + j, segments + i), "chart": "side", "smooth": True,
                      "uv": {i: (i * arc, 0.0), j: ((i + 1) * arc, 0.0), segments + j: ((i + 1) * arc, sz), segments + i: (i * arc, sz)}})
    hull_ring = [(radius * math.cos(2 * math.pi * i / hull_segments), radius * math.sin(2 * math.pi * i / hull_segments)) for i in range(hull_segments)]
    hull = [(x, y, 0.0) for x, y in hull_ring] + [(x, y, sz) for x, y in hull_ring]
    return {"verts": verts, "faces": faces, "hull": hull}


def shape_pyramid(piece: dict) -> dict:
    hx, hy, sz = piece["SizeX"] / 2.0, piece["SizeY"] / 2.0, piece["SizeZ"]
    verts = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (0, 0, sz)]
    faces = [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return {"verts": verts, "faces": [{"v": f} for f in faces], "hull": list(verts)}


def shape_sphere(piece: dict) -> dict:
    build = piece.get("Build", {})
    segments, rings = int(build.get("Segments", 16)), int(build.get("Rings", 8))
    radius = min(piece["SizeX"], piece["SizeY"], piece["SizeZ"]) / 2.0
    verts = [(0.0, 0.0, 0.0)]
    for r in range(1, rings):
        polar = math.pi * r / rings
        for s in range(segments):
            angle = 2 * math.pi * s / segments
            verts.append((radius * math.sin(polar) * math.cos(angle), radius * math.sin(polar) * math.sin(angle), radius - radius * math.cos(polar)))
    top = len(verts)
    verts.append((0.0, 0.0, 2 * radius))
    # Row r (1 .. rings-1) starts at index 1 + (r-1)*segments; r counts up from the bottom pole.
    verts = [(x, y, 2 * radius - z) if 0 < i < top else (x, y, z) for i, (x, y, z) in enumerate(verts)]
    verts = [verts[0]] + [verts[1 + (rings - 1 - r) * segments + s] for r in range(1, rings) for s in range(segments)] + [verts[top]]
    arc_u, arc_v = 2 * math.pi * radius / segments, math.pi * radius / rings

    def index(r: int, s: int) -> int:
        return 1 + (r - 1) * segments + (s % segments)

    faces = []
    for s in range(segments):
        a, b = index(1, s), index(1, s + 1)
        faces.append({"v": (0, a, b), "chart": "ball", "smooth": True, "uv": {0: ((s + 0.5) * arc_u, 0.0), a: (s * arc_u, arc_v), b: ((s + 1) * arc_u, arc_v)}})
        a, b = index(rings - 1, s), index(rings - 1, s + 1)
        faces.append({"v": (top, a, b), "chart": "ball", "smooth": True,
                      "uv": {top: ((s + 0.5) * arc_u, rings * arc_v), a: (s * arc_u, (rings - 1) * arc_v), b: ((s + 1) * arc_u, (rings - 1) * arc_v)}})
        for r in range(1, rings - 1):
            a, b, c, d = index(r, s), index(r, s + 1), index(r + 1, s + 1), index(r + 1, s)
            faces.append({"v": (a, b, c, d), "chart": "ball", "smooth": True,
                          "uv": {a: (s * arc_u, r * arc_v), b: ((s + 1) * arc_u, r * arc_v), c: ((s + 1) * arc_u, (r + 1) * arc_v), d: (s * arc_u, (r + 1) * arc_v)}})
    return {"verts": verts, "faces": faces, "hull": None}


SHAPES = {"Box": shape_box, "Ramp": shape_ramp, "Steps": shape_steps, "Cylinder": shape_cylinder, "Pyramid": shape_pyramid, "Sphere": shape_sphere}


# ---------------------------------------------------------------------------- meshes


def to_blender(points) -> list[tuple[float, float, float]]:
    return [al.ue_to_blender(*p) for p in points]


def pack_charts(sizes: list[tuple[float, float]], gap: float) -> tuple[float, list[tuple[float, float, bool]]]:
    """Shelf-packs rectangles into the unit square. Returns the scale and, for each rectangle,
    the position of its corner and whether it was turned a quarter turn."""
    turned = [h > w for w, h in sizes]
    dims = [(max(w, h), min(w, h)) for w, h in sizes]
    order = sorted(range(len(dims)), key=lambda i: (-dims[i][1], -dims[i][0], i))

    def attempt(scale: float):
        x = y = shelf = 0.0
        places = [None] * len(dims)
        for i in order:
            w, h = dims[i][0] * scale + gap, dims[i][1] * scale + gap
            if w > 1.0 + 1e-9:
                return None
            if x + w > 1.0 + 1e-9:
                x, y, shelf = 0.0, y + shelf, 0.0
            if y + h > 1.0 + 1e-9:
                return None
            places[i] = (x + gap / 2.0, y + gap / 2.0, turned[i])
            x, shelf = x + w, max(shelf, h)
        return places

    low, high = 0.0, 1.0 / max(1e-9, max(d[0] for d in dims))
    best = None
    for _ in range(40):
        middle = (low + high) / 2.0
        places = attempt(middle)
        if places is None:
            high = middle
        else:
            low, best = middle, places
    if best is None:
        raise RuntimeError("lightmap charts do not fit")
    return low, best


def make_mesh(name: str, shape: dict) -> tuple[bpy.types.Mesh, dict]:
    """Creates the mesh with both UV channels. Returns it with a few numbers for the report."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(to_blender(shape["verts"]), [], [tuple(f["v"]) for f in shape["faces"]])
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # One chart per face, or per group of faces that share a "chart" name.
    charts: dict = {}
    for index, face in enumerate(shape["faces"]):
        charts.setdefault(face.get("chart", index), []).append(index)
    corner_uv: dict[tuple[int, int], tuple[float, float]] = {}
    chart_boxes = []
    for key, face_indices in charts.items():
        first = mesh.polygons[face_indices[0]]
        normal = Vector(first.normal)
        if abs(normal.z) > 0.999:
            u_axis = Vector((1.0, 0.0, 0.0))
        else:
            u_axis = Vector((0.0, 0.0, 1.0)).cross(normal).normalized()
        v_axis = normal.cross(u_axis)
        points = {}
        for face_index in face_indices:
            explicit = shape["faces"][face_index].get("uv")
            for vertex in mesh.polygons[face_index].vertices:
                if explicit is not None:
                    points[(face_index, vertex)] = (explicit[vertex][0] / 100.0, explicit[vertex][1] / 100.0)
                else:
                    position = mesh.vertices[vertex].co
                    points[(face_index, vertex)] = (position.dot(u_axis), position.dot(v_axis))
        # Keep the unwrap unmirrored: counter-clockwise in UV when seen from outside.
        polygon = mesh.polygons[face_indices[0]]
        ring = [points[(face_indices[0], v)] for v in polygon.vertices]
        area = sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring)))
        if area < 0.0:
            points = {k: (-u, v) for k, (u, v) in points.items()}
        min_u, min_v = min(p[0] for p in points.values()), min(p[1] for p in points.values())
        max_u, max_v = max(p[0] for p in points.values()), max(p[1] for p in points.values())
        chart_boxes.append((key, points, min_u, min_v, max_u - min_u, max_v - min_v))
        corner_uv.update(points)

    gap = 2.0 / LIGHTMAP_TEXELS
    scale, places = pack_charts([(c[4], c[5]) for c in chart_boxes], gap)
    lightmap_uv = {}
    rects = []
    for (key, points, min_u, min_v, width, height), (px, py, turn) in zip(chart_boxes, places):
        for corner, (u, v) in points.items():
            a, b = (u - min_u) * scale, (v - min_v) * scale
            lightmap_uv[corner] = (px + b, py + a) if turn else (px + a, py + b)
        w, h = (height, width) if turn else (width, height)
        rects.append((px, py, px + w * scale, py + h * scale))

    uv0 = mesh.uv_layers.new(name=UV_NAME)
    uv1 = mesh.uv_layers.new(name=LIGHTMAP_NAME)
    for polygon in mesh.polygons:
        for loop_index, vertex in zip(polygon.loop_indices, polygon.vertices):
            uv0.data[loop_index].uv = corner_uv[(polygon.index, vertex)]
            uv1.data[loop_index].uv = lightmap_uv[(polygon.index, vertex)]
    uv0.active = True
    uv0.active_render = True

    smooth = [bool(f.get("smooth")) for f in shape["faces"]]
    mesh.polygons.foreach_set("use_smooth", smooth)
    if any(smooth):
        mesh.set_sharp_from_angle(angle=math.radians(40.0))
    mesh.update()
    mesh.validate()

    overlap = any(a[0] < b[2] - 1e-6 and b[0] < a[2] - 1e-6 and a[1] < b[3] - 1e-6 and b[1] < a[3] - 1e-6
                  for i, a in enumerate(rects) for b in rects[i + 1:])
    inside = all(-1e-6 <= r[0] and r[2] <= 1.0 + 1e-6 and -1e-6 <= r[1] and r[3] <= 1.0 + 1e-6 for r in rects)
    mesh.calc_loop_triangles()
    info = {
        "Vertices": len(mesh.vertices),
        "Triangles": len(mesh.loop_triangles),
        "LightmapCharts": len(rects),
        "LightmapChartsOverlap": overlap,
        "LightmapInsideUnitSquare": inside,
        "LightmapUsed": round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects), 3),
        "LightmapTexelsPerMetreAt64": round(scale * LIGHTMAP_TEXELS, 2),
    }
    return mesh, info


def mesh_is_closed(mesh: bpy.types.Mesh) -> bool:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    closed = all(len(edge.link_faces) == 2 for edge in bm.edges)
    bm.free()
    return closed


def make_hull(name: str, points) -> tuple[bpy.types.Mesh, dict]:
    """A convex collision hull from its corner points."""
    bm = bmesh.new()
    for point in to_blender(points):
        bm.verts.new(point)
    bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    convex = True
    for polygon in mesh.polygons:
        for vertex in mesh.vertices:
            if (vertex.co - polygon.center).dot(polygon.normal) > 1e-4:
                convex = False
    return mesh, {"HullVertices": len(mesh.vertices), "HullFaces": len(mesh.polygons), "HullConvex": convex, "HullClosed": mesh_is_closed(mesh)}


# ---------------------------------------------------------------------------- materials


def hex_to_linear(colour: str) -> tuple[float, float, float, float]:
    value = colour.lstrip("#")
    channels = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return (linear[0], linear[1], linear[2], 1.0)


def make_material(name: str, colour: str, floor_grid: bool = False) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    rgba = hex_to_linear(colour)
    material.diffuse_color = rgba
    if material.node_tree is None:  # older versions; newer ones always have a node tree
        material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Roughness"].default_value = 0.85
    if floor_grid:
        # Preview only: a faint 4 m check on the floor, taken from the world position.
        geometry = nodes.new("ShaderNodeNewGeometry")
        split = nodes.new("ShaderNodeSeparateXYZ")
        join = nodes.new("ShaderNodeCombineXYZ")
        check = nodes.new("ShaderNodeTexChecker")
        links.new(geometry.outputs["Position"], split.inputs["Vector"])
        links.new(split.outputs["X"], join.inputs["X"])
        links.new(split.outputs["Y"], join.inputs["Y"])
        join.inputs["Z"].default_value = 0.5
        links.new(join.outputs["Vector"], check.inputs["Vector"])
        check.inputs["Scale"].default_value = 0.25
        check.inputs["Color1"].default_value = tuple(c * 1.10 for c in rgba[:3]) + (1.0,)
        check.inputs["Color2"].default_value = tuple(c * 0.90 for c in rgba[:3]) + (1.0,)
        links.new(check.outputs["Color"], shader.inputs["Base Color"])
    return material


# ---------------------------------------------------------------------------- scene building


def new_collection(scene: bpy.types.Scene, name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    collection = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(collection)
    return collection


def build_kit(scene: bpy.types.Scene, kit_file: dict, materials: dict) -> tuple[dict, dict]:
    """One mesh per kit piece at the origin of the Kit scene, each in its own collection with its hulls."""
    meshes, report = {}, {}
    for piece in kit_file["Pieces"]:
        name = piece["Piece"]
        shape = SHAPES[piece["Shape"]](piece)
        mesh, info = make_mesh(name, shape)
        mesh.materials.append(materials[piece["Material"]])
        collection = new_collection(scene, name)
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        info["Closed"] = mesh_is_closed(mesh)
        corners = [Vector(c) for c in obj.bound_box]
        size = [max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)]
        info["SizeCm"] = [round(s * 100.0, 3) for s in size]
        info["PivotAtBottomCentre"] = all(abs(max(c[i] for c in corners) + min(c[i] for c in corners)) < 1e-5 for i in (0, 1)) and abs(min(c[2] for c in corners)) < 1e-6
        info["Hulls"] = []
        if piece["Collision"] != "None" and shape["hull"]:
            hull_name = "UCX_%s_01" % name
            hull_mesh, hull_info = make_hull(hull_name, shape["hull"])
            hull = bpy.data.objects.new(hull_name, hull_mesh)
            hull.display_type = "WIRE"
            hull.hide_render = True
            collection.objects.link(hull)
            hull_info["Name"] = hull_name
            info["Hulls"].append(hull_info)
        meshes[name] = mesh
        report[name] = info
    return meshes, report


def make_figure() -> bpy.types.Mesh:
    """A plain 180 cm figure for scale. Preview only, never exported. Faces -Y in Blender."""
    bm = bmesh.new()

    def block(x0, x1, y0, y1, z0, z1, taper=1.0):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        made = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        for vert in made:
            top = vert.co.z > 0
            scale = 1.0 if top else taper
            vert.co = Vector((cx + vert.co.x * (x1 - x0) * scale, cy + vert.co.y * (y1 - y0) * scale, z1 if top else z0))

    block(-0.19, -0.03, -0.09, 0.09, 0.0, 0.88, 0.75)  # legs
    block(0.03, 0.19, -0.09, 0.09, 0.0, 0.88, 0.75)
    block(-0.21, 0.21, -0.12, 0.12, 0.88, 1.50, 0.80)  # torso
    block(-0.31, -0.23, -0.06, 0.06, 0.82, 1.46, 0.85)  # arms
    block(0.23, 0.31, -0.06, 0.06, 0.82, 1.46, 0.85)
    block(-0.05, 0.05, -0.05, 0.05, 1.50, 1.60)  # neck
    head = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.11)["verts"]
    for vert in head:
        vert.co.z += FIGURE_HEIGHT - 0.11
    mesh = bpy.data.meshes.new("Preview_Figure180")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def make_pad(name: str, shape: str) -> bpy.types.Mesh:
    """A flat spawn marker on the floor: a triangle that points forward, or a disc."""
    bm = bmesh.new()
    if shape == "triangle":
        ring = [(1.2, 0.0), (-0.8, 0.95), (-0.8, -0.95)]
    else:
        ring = [(0.95 * math.cos(2 * math.pi * i / 32), 0.95 * math.sin(2 * math.pi * i / 32)) for i in range(32)]
    low = [bm.verts.new((x, y, 0.0)) for x, y in ring]
    high = [bm.verts.new((x, y, 0.04)) for x, y in ring]
    bm.faces.new(high)
    bm.faces.new(low[::-1])
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        bm.faces.new((low[i], low[j], high[j], high[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_arena(scene: bpy.types.Scene, layout: dict, meshes: dict, materials: dict) -> dict:
    """Places a linked copy of the kit mesh for every placement, plus spawn pads and figures."""
    arena = new_collection(scene, layout["Name"])
    preview = new_collection(scene, "Preview")
    objects = []
    for index, placement in enumerate(layout["Placements"]):
        obj = bpy.data.objects.new("%s_%03d" % (placement["Piece"], index), meshes[placement["Piece"]])
        obj.location = al.ue_to_blender(placement["X"], placement["Y"], placement["Z"])
        obj.rotation_euler = (0.0, 0.0, al.ue_yaw_to_blender_rz(placement["Yaw"]))
        obj["Tag"] = placement.get("Tag", "")
        arena.objects.link(obj)
        objects.append(obj)
    figure_mesh = make_figure()
    figure_mesh.materials.append(materials["M_Preview_Figure"])
    figures, pads = [], []
    for index, spawn in enumerate(layout["Spawns"]):
        side = "A" if index == 0 else "B"
        pad_mesh = make_pad("Preview_SpawnPad_%s" % side, "triangle" if side == "A" else "disc")
        pad_mesh.materials.append(materials["MI_Arena_Side%s" % side])
        pad = bpy.data.objects.new("Preview_SpawnPad_%s" % spawn["Id"], pad_mesh)
        pad.location = al.ue_to_blender(spawn["X"], spawn["Y"], spawn["Z"])
        pad.rotation_euler = (0.0, 0.0, al.ue_yaw_to_blender_rz(spawn["Yaw"]))
        preview.objects.link(pad)
        pads.append(pad)
        figure = bpy.data.objects.new("Preview_Figure_%s" % spawn["Id"], figure_mesh)
        figure.location = pad.location
        figure.rotation_euler = (0.0, 0.0, al.ue_yaw_to_blender_rz(spawn["Yaw"] - 90.0))
        preview.objects.link(figure)
        figures.append(figure)
    return {"objects": objects, "figures": figures, "pads": pads, "preview": preview}


def aim_light(sun: bpy.types.Object, elevation: float, azimuth: float) -> None:
    """Points a sun lamp: elevation above the horizon and compass direction it shines from, in degrees."""
    direction = Vector((math.cos(math.radians(elevation)) * math.cos(math.radians(azimuth)),
                        math.cos(math.radians(elevation)) * math.sin(math.radians(azimuth)), math.sin(math.radians(elevation))))
    sun.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()


def add_light(scene: bpy.types.Scene, collection: bpy.types.Collection, elevation: float, azimuth: float, strength: float = 2.2) -> bpy.types.Object:
    data = bpy.data.lights.new("Preview_Sun", "SUN")
    data.energy = strength
    data.angle = math.radians(6.0)
    sun = bpy.data.objects.new("Preview_Sun_%s" % scene.name, data)
    aim_light(sun, elevation, azimuth)
    collection.objects.link(sun)
    return sun


def setup_render(scene: bpy.types.Scene, samples: int) -> None:
    scene.render.engine = "CYCLES"  # the only renderer that works without a graphics card
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.seed = 0
    scene.cycles.max_bounces = 4
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except TypeError:
        pass
    world = bpy.data.worlds.get("Preview_World")
    if world is None:
        world = bpy.data.worlds.new("Preview_World")
        if world.node_tree is None:
            world.use_nodes = True
        background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        background.inputs["Color"].default_value = (0.55, 0.55, 0.55, 1.0)
        background.inputs["Strength"].default_value = 1.0
    scene.world = world


def add_camera(scene: bpy.types.Scene, collection: bpy.types.Collection, name: str, location, target=None, rotation=None) -> bpy.types.Object:
    camera = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    camera.location = location
    if target is not None:
        camera.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    if rotation is not None:
        camera.rotation_euler = rotation
    camera.data.clip_start = 0.1
    camera.data.clip_end = 500.0
    collection.objects.link(camera)
    scene.view_layers[0].update()  # so that the camera's world matrix is valid for project()
    return camera


def render(scene: bpy.types.Scene, camera: bpy.types.Object, width: int, height: int, path: str) -> None:
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = path
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True, scene=scene.name)


def project(scene: bpy.types.Scene, camera: bpy.types.Object, point, width: int, height: int) -> tuple[float, float]:
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = width, height
    view = world_to_camera_view(scene, camera, Vector(point))
    return view.x * width, (1.0 - view.y) * height


# ---------------------------------------------------------------------------- drawing on renders


def font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def label(draw, xy, text: str, size: int = 18, fill=(255, 255, 255), anchor: str = "la", outline=(20, 20, 20)) -> None:
    draw.text(xy, text, font=font(size), fill=fill, anchor=anchor, stroke_width=max(2, size // 8), stroke_fill=outline)


def compose(render_path: str, out_path: str, background, draw_on, header: int = 0, footer: int = 0) -> None:
    """Puts the transparent render on a plain background with room above and below, lets
    `draw_on(draw, top, size)` add labels, and saves a JPEG below 400 KB. Needs Pillow."""
    try:
        if os.environ.get("ARENA_NO_PILLOW"):
            raise ImportError("switched off for a test")
        from PIL import Image, ImageDraw
    except ImportError:
        # A normal Blender does not ship Pillow. The picture is still written, without labels.
        print("NOTE: Pillow is not installed in this Python, so %s has no title, labels or legend. See Art/Arena/README.md." % os.path.basename(out_path))
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        image = bpy.data.images.load(render_path)
        settings = bpy.context.scene.render.image_settings
        before = (settings.file_format, settings.color_mode, settings.quality)
        settings.file_format, settings.color_mode, settings.quality = "JPEG", "RGB", 85
        image.save_render(out_path, scene=bpy.context.scene)
        settings.file_format, settings.color_mode, settings.quality = before
        bpy.data.images.remove(image)
        os.remove(render_path)
        return
    shot = Image.open(render_path).convert("RGBA")
    canvas = Image.new("RGBA", (shot.width, shot.height + header + footer), background + (255,))
    canvas.alpha_composite(shot, (0, header))
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw_on(draw, header, canvas.size)
    image = canvas.convert("RGB")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    for quality in (88, 82, 76, 70, 64):
        image.save(out_path, "JPEG", quality=quality, optimize=True)
        if os.path.getsize(out_path) < 390 * 1024:
            break
    os.remove(render_path)


def swatch(draw, x: int, y: int, colour: str, text: str, shape: str = "square") -> int:
    rgb = tuple(int(colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    if shape == "triangle":
        draw.polygon([(x, y + 22), (x + 11, y), (x + 22, y + 22)], fill=rgb, outline=(0, 0, 0))
    elif shape == "disc":
        draw.ellipse([x, y, x + 22, y + 22], fill=rgb, outline=(0, 0, 0))
    else:
        draw.rectangle([x, y, x + 22, y + 22], fill=rgb, outline=(0, 0, 0))
    draw.text((x + 30, y + 11), text, font=font(17), fill=(235, 235, 235), anchor="lm")
    return x + 30 + int(draw.textlength(text, font=font(17))) + 26


def legend(draw, x: int, y: int, kit_file: dict) -> None:
    colours = {name: entry["Colour"] for name, entry in kit_file["Materials"].items()}
    heights = kit_file["Heights"]
    x = swatch(draw, x, y, colours["MI_Arena_Grey_Floor"], "floor (4 m check)")
    x = swatch(draw, x, y, colours["MI_Arena_Grey_Low"], "low, %.1f m: one jump" % (heights["Low"] / 100.0))
    x = swatch(draw, x, y, colours["MI_Arena_Grey_High"], "high, %.1f m: double jump" % (heights["High"] / 100.0))
    x = swatch(draw, x, y, colours["MI_Arena_Grey_Boundary"], "boundary, %.0f m" % (heights["Boundary"] / 100.0))
    x = swatch(draw, x, y, colours["MI_Arena_SideA"], "side A: orange, pointed", "triangle")
    swatch(draw, x, y, colours["MI_Arena_SideB"], "side B: blue, round", "disc")


# ---------------------------------------------------------------------------- the previews


def tag_groups(layout: dict) -> dict:
    """Bounding box (Unreal cm) of the side-A and shared set pieces, for labels."""
    kit = al.kit_by_name(layout["Kit"])
    names = {"SM_Arena_Pillar": "pillar", "SM_Arena_Ramp": "ramp", "SM_Arena_Steps": "steps", "SM_Arena_WallHalf": "low wall",
             "SM_Arena_PlatformLow": "terrace", "SM_Arena_BlockTall": "tall block"}
    groups: dict = {}
    for placement in layout["Placements"]:
        tag = placement.get("Tag", "")
        if tag.startswith("B.") or placement["Piece"] not in names:
            continue
        text = names[placement["Piece"]]
        if tag == "Centre":
            text = "centre slab"
        elif tag.endswith("Tower"):
            text = "tower"
        key = (tag, text) if placement["Piece"] in ("SM_Arena_PlatformLow", "SM_Arena_BlockTall") else (tag, text, placement["X"], placement["Y"])
        b = al.box(kit[placement["Piece"]], placement)
        old = groups.get(key)
        groups[key] = b if old is None else (min(old[0], b[0]), min(old[1], b[1]), min(old[2], b[2]), max(old[3], b[3]), max(old[4], b[4]), max(old[5], b[5]))
    return {key: (key[1], box) for key, box in groups.items()}


def render_overview(scene, parts, layout, kit_file, facts, quick: bool) -> str:
    width, height = (800, 450) if quick else (1600, 900)
    bounds = (layout["BoundsMinX"], layout["BoundsMinY"], layout["BoundsMaxX"], layout["BoundsMaxY"])
    # The camera stands outside the -Y wall (Unreal), so that wall and its markers are hidden.
    hidden = [o for o in parts["objects"] if o.location.y > -bounds[1] / 100.0 - 0.01]
    for obj in hidden:
        obj.hide_render = True
    camera = add_camera(scene, parts["preview"], "Cam_Overview", al.ue_to_blender(-2100.0, -5600.0, 4300.0), target=al.ue_to_blender(0.0, 250.0, 0.0))
    camera.data.lens = 50.0
    corners = [al.ue_to_blender(x, y, z) for x in (bounds[0] - 200, bounds[2] + 200) for y in (bounds[1], bounds[3] + 200) for z in (0.0, 1000.0)]
    while camera.data.lens > 15.0:
        points = [world_to_camera_view(scene, camera, Vector(c)) for c in corners]
        if all(0.02 < p.x < 0.98 and 0.03 < p.y < 0.97 for p in points):
            break
        camera.data.lens -= 0.5
    raw = os.path.join(PREVIEW_DIR, "_overview.png")
    render(scene, camera, width, height, raw)
    spawn_px = [(s["Id"], project(scene, camera, al.ue_to_blender(s["X"], s["Y"], s["Z"] + 260.0), width, height)) for s in layout["Spawns"]]
    for obj in hidden:
        obj.hide_render = False
    scale = width / 1600.0

    def draw_on(draw, top, size):
        label(draw, (24, 16), "%s: overview" % layout["Name"], 30)
        label(draw, (24, 56), "Floor %.0f m x %.0f m. The near wall is hidden so the inside can be seen. Figures are %.0f cm tall." % (
            facts["FootprintX"] / 100.0, facts["FootprintY"] / 100.0, FIGURE_HEIGHT * 100.0), 18)
        for spawn_id, (x, y) in spawn_px:
            label(draw, (x, y + top), "spawn %s" % spawn_id, int(22 * max(scale, 0.7)), anchor="ms")
        draw.rectangle([0, size[1] - 46, size[0], size[1]], fill=(30, 30, 30, 255))
        legend(draw, 24, size[1] - 34, kit_file)

    out = os.path.join(PREVIEW_DIR, "arena_greybox_01_overview.jpg")
    compose(raw, out, (58, 60, 64), draw_on, header=0, footer=46)
    return out


def render_topdown(scene, parts, layout, kit_file, facts, quick: bool) -> str:
    bounds = (layout["BoundsMinX"], layout["BoundsMinY"], layout["BoundsMaxX"], layout["BoundsMaxY"])
    span_x = (bounds[2] - bounds[0]) / 100.0 + 10.0  # metres shown, with the wall and a margin
    span_y = (bounds[3] - bounds[1]) / 100.0 + 8.0
    width = 800 if quick else 1600
    height = int(round(width * span_y / span_x / 2.0)) * 2
    camera = add_camera(scene, parts["preview"], "Cam_TopDown", (0.0, 0.0, 60.0), rotation=(0.0, 0.0, 0.0))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = span_x
    for figure in parts["figures"]:
        figure.hide_render = True
    aim_light(parts["sun"], 80.0, 135.0)  # nearly overhead, so the walls do not shade the map
    raw = os.path.join(PREVIEW_DIR, "_topdown.png")
    render(scene, camera, width, height, raw)
    aim_light(parts["sun"], *SUN_DEFAULT)
    for figure in parts["figures"]:
        figure.hide_render = False
    per_cm = width / (span_x * 100.0)
    header, footer = int(64 * width / 1600), int(118 * width / 1600)
    k = width / 1600.0

    def px(x_cm: float, y_cm: float) -> tuple[float, float]:
        # Unreal +X is to the right and Unreal +Y is down the page: the arena seen from above.
        return width / 2.0 + x_cm * per_cm, header + height / 2.0 + y_cm * per_cm

    def draw_on(draw, top, size):
        label(draw, (int(24 * k), int(14 * k)), "%s: map from above" % layout["Name"], int(30 * k))
        label(draw, (size[0] - int(24 * k), int(24 * k)), "grid 4 m   |   numbers along the edges are metres from the centre", int(17 * k), anchor="ra")
        step = 400
        for x in range(int(bounds[0]), int(bounds[2]) + 1, step):
            draw.line([px(x, bounds[1]), px(x, bounds[3])], fill=(0, 0, 0, 70), width=1)
            if x % 800 == 0:
                label(draw, (px(x, bounds[3])[0], px(x, bounds[3] + 215)[1]), "%d" % (x // 100), int(15 * k), anchor="mm")
        for y in range(int(bounds[1]), int(bounds[3]) + 1, step):
            draw.line([px(bounds[0], y), px(bounds[2], y)], fill=(0, 0, 0, 70), width=1)
            if bounds[1] < y < bounds[3]:
                label(draw, (px(bounds[0] - 100, y)[0], px(0, y)[1]), "%d" % (y // 100), int(15 * k), anchor="mm")
        for text, box in tag_groups(layout).values():
            cx, cy = (box[0] + box[3]) / 2.0, (box[1] + box[4]) / 2.0
            words = text if text in ("ramp", "steps") else "%s %.1f m" % (text, box[5] / 100.0)
            label(draw, px(cx, cy), words, int(15 * k), anchor="mm")
        path = facts.get("WalkPath")
        if path:
            for a, b in zip(path, path[1:]):
                length = math.hypot(b[0] - a[0], b[1] - a[1])
                dashes = max(1, int(length / 120.0))
                for i in range(dashes):
                    if i % 2 == 0:
                        t0, t1 = i / dashes, (i + 1) / dashes
                        draw.line([px(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0), px(a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)],
                                  fill=(255, 255, 255, 230), width=max(2, int(3 * k)))
            middle = path[len(path) // 2 - 1]
            label(draw, px(middle[0] - 150, middle[1] + 90), "shortest walk %.0f m, %.1f s" % (facts["WalkPathLength"] / 100.0, facts["WalkTime"]), int(15 * k), anchor="rm")
        colours = {name: entry["Colour"] for name, entry in kit_file["Materials"].items()}
        for index, spawn in enumerate(layout["Spawns"]):
            x, y = px(spawn["X"], spawn["Y"])
            fx, fy = al.forward_vector(spawn["Yaw"])
            r = 26 * k
            rgb = tuple(int(colours["MI_Arena_Side%s" % ("A" if index == 0 else "B")].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
            if index == 0:
                draw.polygon([(x + fx * r * 1.5, y + fy * r * 1.5), (x - fx * r - fy * r * 1.1, y - fy * r + fx * r * 1.1), (x - fx * r + fy * r * 1.1, y - fy * r - fx * r * 1.1)], fill=rgb, outline=(0, 0, 0))
            else:
                draw.ellipse([x - r, y - r, x + r, y + r], fill=rgb, outline=(0, 0, 0))
                draw.line([(x + fx * r, y + fy * r), (x + fx * r * 2.0, y + fy * r * 2.0)], fill=(0, 0, 0), width=max(3, int(5 * k)))
            label(draw, (x - fx * 4 * k, y), spawn["Id"], int(24 * k), anchor="mm")
            label(draw, (x, y + r * 2.1), "spawn %s" % spawn["Id"], int(16 * k), anchor="mm")
        base = size[1] - footer
        draw.rectangle([0, base, size[0], size[1]], fill=(30, 30, 30, 255))
        bar = 800 * per_cm
        x0, y0 = int(24 * k), base + int(22 * k)
        draw.rectangle([x0, y0, x0 + bar, y0 + 10 * k], fill=(235, 235, 235))
        draw.rectangle([x0, y0, x0 + bar / 2.0, y0 + 10 * k], fill=(120, 120, 120), outline=(235, 235, 235))
        label(draw, (x0, y0 + 14 * k), "0", int(15 * k))
        label(draw, (x0 + bar / 2.0, y0 + 14 * k), "4 m", int(15 * k), anchor="ma")
        label(draw, (x0 + bar, y0 + 14 * k), "8 m", int(15 * k), anchor="ma")
        draw.text((x0 + bar + 40 * k, y0 + 6 * k), "Spawn to spawn %.0f m in a straight line; the centre slab blocks it. Side B is side A turned half a turn about the centre." % (
            facts["SpawnDistance"] / 100.0), font=font(int(17 * k)), fill=(235, 235, 235), anchor="lm")
        if k >= 1.0:
            legend(draw, x0, base + 76, kit_file)

    out = os.path.join(PREVIEW_DIR, "arena_greybox_01_topdown.jpg")
    compose(raw, out, (58, 60, 64), draw_on, header=header, footer=footer)
    return out


def render_spawn_view(scene, parts, layout, metrics: am.Metrics, quick: bool) -> str:
    width, height = (800, 450) if quick else (1600, 900)
    spawn = layout["Spawns"][0]
    fx, fy = al.forward_vector(spawn["Yaw"])
    rx, ry = -fy, fx  # Unreal right-hand side of the character
    x = spawn["X"] - fx * metrics.camera_arm_length + rx * metrics.camera_shoulder_right
    y = spawn["Y"] - fy * metrics.camera_arm_length + ry * metrics.camera_shoulder_right
    z = spawn["Z"] + metrics.camera_height
    target = (x + fx * 1000.0, y + fy * 1000.0, z)
    camera = add_camera(scene, parts["preview"], "Cam_Spawn%s" % spawn["Id"], al.ue_to_blender(x, y, z), target=al.ue_to_blender(*target))
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.angle = math.radians(metrics.camera_fov)
    camera.data.clip_start = 0.05
    raw = os.path.join(PREVIEW_DIR, "_spawn.png")
    render(scene, camera, width, height, raw)
    k = width / 1600.0

    def draw_on(draw, top, size):
        cx, cy = size[0] / 2.0, size[1] / 2.0
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            draw.line([(cx + dx * 6 * k, cy + dy * 6 * k), (cx + dx * 16 * k, cy + dy * 16 * k)], fill=(255, 255, 255, 230), width=max(1, int(2 * k)))
        label(draw, (int(24 * k), int(16 * k)), "%s: what the player at spawn %s sees" % (layout["Name"], spawn["Id"]), int(30 * k))
        label(draw, (int(24 * k), int(56 * k)), "Shoulder camera: %.0f cm behind, %.0f cm right, %.0f cm above the middle of the body; %.0f degree field of view. The cross is the aim point." % (
            metrics.camera_arm_length, metrics.camera_shoulder_right, metrics.camera_shoulder_up, metrics.camera_fov), int(18 * k))
        label(draw, (int(24 * k), size[1] - int(34 * k)), "The other spawn is %.0f m ahead, behind the tall slab in the middle. The figure is %.0f cm tall." % (
            math.hypot(layout["Spawns"][1]["X"] - spawn["X"], layout["Spawns"][1]["Y"] - spawn["Y"]) / 100.0, FIGURE_HEIGHT * 100.0), int(18 * k))

    out = os.path.join(PREVIEW_DIR, "arena_greybox_01_spawn_view.jpg")
    compose(raw, out, (150, 156, 165), draw_on)
    return out


def render_kit_sheet(kit_file: dict, meshes: dict, materials: dict, samples: int, quick: bool, hulls: bool = False) -> str:
    """Every kit piece on one sheet at the same scale, each with a 180 cm figure beside it."""
    name = "KitHulls" if hulls else "KitSheet"
    scene = bpy.data.scenes.new(name)
    setup_render(scene, samples)
    sheet = new_collection(scene, name)
    order_back = ["SM_Arena_WallBoundary", "SM_Arena_BlockTall", "SM_Arena_Pillar", "SM_Arena_MarkerA", "SM_Arena_MarkerB"]
    order_front = ["SM_Arena_Floor", "SM_Arena_PlatformLow", "SM_Arena_WallHalf", "SM_Arena_Ramp", "SM_Arena_Steps"]
    known = set(order_back + order_front)
    extra = [p["Piece"] for p in kit_file["Pieces"] if p["Piece"] not in known]
    rows = [[n for n in order_back if n in meshes], [n for n in order_front if n in meshes] + extra]
    pieces = {p["Piece"]: p for p in kit_file["Pieces"]}
    column, row_gap = 7.6, 11.0
    figure_mesh = bpy.data.meshes.get("Preview_Figure180") or make_figure()
    if not figure_mesh.materials:
        figure_mesh.materials.append(materials["M_Preview_Figure"])
    ground_mesh = bpy.data.meshes.new("Preview_Ground")
    span = column * max(len(r) for r in rows)
    ground_mesh.from_pydata([(-span, -60.0, -0.01), (span, -60.0, -0.01), (span, 150.0, -0.01), (-span, 150.0, -0.01)], [], [(0, 1, 2, 3)])
    ground_mesh.materials.append(materials["M_Preview_Ground"])
    sheet.objects.link(bpy.data.objects.new("Preview_Ground_%s" % name, ground_mesh))
    anchors = []
    for row_index, row in enumerate(rows):
        for column_index, piece_name in enumerate(row):
            piece = pieces[piece_name]
            x = (column_index - (len(row) - 1) / 2.0) * column
            y = row_gap / 2.0 if row_index == 0 else -row_gap / 2.0
            obj = bpy.data.objects.new("%s_%s" % (name, piece_name), meshes[piece_name])
            obj.location = (x - 0.5, y, 0.0)
            obj.rotation_euler = (0.0, 0.0, math.radians(-32.0))
            sheet.objects.link(obj)
            if piece["Material"].endswith("Grey_Floor"):
                # The floor's 4 m check follows the world, which misleads on a turned sample tile.
                obj.material_slots[0].link = "OBJECT"
                obj.material_slots[0].material = materials["M_Preview_FloorPlain"]
            if hulls:
                source = bpy.data.objects.get("UCX_%s_01" % piece_name)
                obj.display_type = "WIRE"
                if source is not None:
                    hull = bpy.data.objects.new("%s_UCX_%s" % (name, piece_name), source.data.copy())
                    hull.data.materials.append(materials["M_Preview_Hull"])
                    hull.location, hull.rotation_euler = obj.location, obj.rotation_euler
                    sheet.objects.link(hull)
                    obj.hide_render = True
            reach = math.hypot(piece["SizeX"], piece["SizeY"]) / 200.0
            figure = bpy.data.objects.new("%s_Figure_%s" % (name, piece_name), figure_mesh)
            figure.location = (x - 0.5 + min(reach, 2.6) + 0.55, y - 1.0, 0.0)
            figure.rotation_euler = (0.0, 0.0, math.radians(20.0))
            sheet.objects.link(figure)
            anchors.append((piece, (x, y - min(reach, 2.9) - 1.5, 0.0), source is not None if hulls else True))
    add_light(scene, sheet, 52.0, 205.0)
    width = 800 if quick else 1600
    height = int(width * 0.60)
    elevation = math.radians(28.0)
    distance = 80.0
    camera = add_camera(scene, sheet, "Cam_%s" % name, (0.0, -distance * math.cos(elevation), distance * math.sin(elevation) + 1.0), target=(0.0, 0.0, 1.0))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = column * max(len(r) for r in rows) + 1.0
    camera.data.shift_y = 0.03
    raw = os.path.join(PREVIEW_DIR, "_%s.png" % name.lower())
    render(scene, camera, width, height, raw)
    spots = [(piece, project(scene, camera, point, width, height), has) for piece, point, has in anchors]
    k = width / 1600.0

    def draw_on(draw, top, size):
        title = "Arena kit: collision hulls (what the game collides with)" if hulls else "Arena kit: the %d pieces, all at the same scale" % len(spots)
        label(draw, (int(24 * k), int(14 * k)), title, int(30 * k))
        note = "Each hull is exported in the piece's FBX file as UCX_<piece>_01. The two markers have no collision." if hulls else \
            "Sizes are length x width x height in metres. The figure beside each piece is %.0f cm tall." % (FIGURE_HEIGHT * 100.0)
        label(draw, (int(24 * k), int(54 * k)), note, int(18 * k))
        for piece, (x, y), has in spots:
            label(draw, (x, y + top), piece["Label"], int(19 * k), anchor="ma")
            label(draw, (x, y + top + 24 * k), piece["Piece"], int(14 * k), anchor="ma", fill=(215, 215, 215))
            size_text = "%.1f x %.1f x %.1f m" % (piece["SizeX"] / 100.0, piece["SizeY"] / 100.0, piece["SizeZ"] / 100.0)
            if hulls:
                size_text = ("hull: %d corners" % len(bpy.data.objects["UCX_%s_01" % piece["Piece"]].data.vertices)) if has else "no collision"
            label(draw, (x, y + top + 43 * k), size_text, int(15 * k), anchor="ma")

    out = os.path.join(PREVIEW_DIR, "arena_kit_%s.jpg" % ("hulls" if hulls else "sheet"))
    compose(raw, out, (70, 72, 76), draw_on)
    return out


# ---------------------------------------------------------------------------- export and checks


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        digest.update(handle.read())
    return digest.hexdigest()


def read_fbx_facts(path: str) -> dict:
    """Reads back what matters from an exported file with the FBX add-on's own parser."""
    import io_scene_fbx.parse_fbx as parse_fbx
    root, version = parse_fbx.parse(path)
    facts = {"FbxVersion": version, "Models": [], "UnitScaleFactor": None, "NodeScales": [], "NodeRotations": [], "ExtentCm": None, "UvSets": []}
    low, high = [math.inf] * 3, [-math.inf] * 3

    def walk(element, inside: str) -> None:
        for child in element.elems:
            name = child.id.decode()
            if name == "P" and child.props:
                if child.props[0] == b"UnitScaleFactor":
                    facts["UnitScaleFactor"] = child.props[4]
                elif child.props[0] == b"Lcl Scaling" and inside == "Model":
                    facts["NodeScales"].append(list(child.props[4:7]))
                elif child.props[0] == b"Lcl Rotation" and inside == "Model":
                    facts["NodeRotations"].append(list(child.props[4:7]))
            elif name == "Model":
                facts["Models"].append(child.props[1].split(b"\x00")[0].decode())
            elif name == "Vertices":
                values = child.props[0]
                for i in range(0, len(values), 3):
                    for axis in range(3):
                        low[axis] = min(low[axis], values[i + axis])
                        high[axis] = max(high[axis], values[i + axis])
            elif name == "LayerElementUV":
                for sub in child.elems:
                    if sub.id == b"Name":
                        facts["UvSets"].append(sub.props[0].decode())
            walk(child, name)

    walk(root, "")
    facts["ExtentCm"] = [round(high[a] - low[a], 3) for a in range(3)]
    facts["UvSets"] = sorted(set(facts["UvSets"]))
    return facts


def export_kit(kit_scene: bpy.types.Scene, kit_file: dict, kit_report: dict) -> dict:
    os.makedirs(EXPORT_DIR, exist_ok=True)
    for old in os.listdir(EXPORT_DIR):
        if old.startswith("SM_Arena_") and old.endswith(".fbx"):
            os.remove(os.path.join(EXPORT_DIR, old))
    files = {}
    with bpy.context.temp_override(scene=kit_scene, view_layer=kit_scene.view_layers[0]):
        for piece in kit_file["Pieces"]:
            name = piece["Piece"]
            path = os.path.join(EXPORT_DIR, name + ".fbx")
            bpy.ops.export_scene.fbx(filepath=path, collection=name, **FBX_OPTIONS)
            facts = read_fbx_facts(path)
            # Y is up in the file: FBX (x, y, z) = Blender (x, z, -y) x 100.
            wanted = [piece["SizeX"], piece["SizeZ"], piece["SizeY"]]
            if piece["Shape"] in ("Cylinder", "Sphere"):
                wanted = None
            problems = []
            if facts["UnitScaleFactor"] != 1.0:
                problems.append("UnitScaleFactor is %r, expected 1.0" % facts["UnitScaleFactor"])
            if any(abs(v - 1.0) > 1e-6 for scale in facts["NodeScales"] for v in scale):
                problems.append("a node has a scale other than 1")
            if any(abs(v) > 1e-4 for rotation in facts["NodeRotations"] for v in rotation):
                problems.append("a node has a rotation")
            expected_models = [name] + [h["Name"] for h in kit_report[name]["Hulls"]]
            if sorted(facts["Models"]) != sorted(expected_models):
                problems.append("objects in the file are %r, expected %r" % (facts["Models"], expected_models))
            if wanted and any(abs(a - b) > 0.01 for a, b in zip(facts["ExtentCm"], wanted)):
                problems.append("extent %r cm, expected %r" % (facts["ExtentCm"], wanted))
            if facts["UvSets"] != sorted([UV_NAME, LIGHTMAP_NAME]):
                problems.append("UV sets are %r" % facts["UvSets"])
            files[name] = {"File": os.path.relpath(path, REPO).replace(os.sep, "/"), "Bytes": os.path.getsize(path), "Sha256": sha256(path),
                           "FbxVersion": facts["FbxVersion"], "UnitScaleFactor": facts["UnitScaleFactor"], "ExtentCmInFile": facts["ExtentCm"],
                           "Objects": sorted(facts["Models"]), "UvSets": facts["UvSets"], "Problems": problems}
    return files


def world_size_cm(obj: bpy.types.Object) -> list[float]:
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return [round((max(c[i] for c in corners) - min(c[i] for c in corners)) * 100.0, 2) for i in range(3)]


def verify_reimport(kit_file: dict, names: list[str]) -> list[dict]:
    """Imports exported files into an empty scene and compares names and sizes with the kit table.
    This empties the current Blender session, so it runs last."""
    pieces = {p["Piece"]: p for p in kit_file["Pieces"]}
    results = []
    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.join(EXPORT_DIR, name + ".fbx")
        bpy.ops.wm.fbx_import(filepath=path)
        piece = pieces[name]
        found = sorted(o.name for o in bpy.data.objects)
        result = {"File": name + ".fbx", "Objects": found, "Problems": []}
        obj = bpy.data.objects.get(name)
        if obj is None:
            result["Problems"].append("no object named %s" % name)
        else:
            bpy.context.view_layer.update()
            # Sizes are measured in the scene, not in the object's own axes: the file holds
            # centimetres with Y up, and Blender's importer turns that back into metres with Z up
            # by giving the object a scale of 0.01 and a quarter turn instead of changing the mesh.
            dims = world_size_cm(obj)
            result["DimensionsCm"] = dims
            result["ObjectScaleInBlender"] = [round(s, 4) for s in obj.scale]
            result["UvMaps"] = [layer.name for layer in obj.data.uv_layers]
            result["Materials"] = [m.name for m in obj.data.materials if m]
            corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            result["LowestPointCm"] = round(min(c.z for c in corners) * 100.0, 3)
            centre = [(max(c[i] for c in corners) + min(c[i] for c in corners)) * 50.0 for i in (0, 1)]
            if max(abs(v) for v in centre) > 0.01:
                result["Problems"].append("the pivot is not at the centre: offset %r cm" % [round(v, 3) for v in centre])
            wanted = [piece["SizeX"], piece["SizeY"], piece["SizeZ"]]
            if any(abs(a - b) > 0.05 for a, b in zip(dims, wanted)):
                result["Problems"].append("dimensions %r cm, expected %r" % (dims, wanted))
            if result["UvMaps"] != [UV_NAME, LIGHTMAP_NAME]:
                result["Problems"].append("UV maps are %r" % result["UvMaps"])
            if result["Materials"] != [piece["Material"]]:
                result["Problems"].append("materials are %r" % result["Materials"])
            if abs(result["LowestPointCm"]) > 0.01:
                result["Problems"].append("the pivot is not at the bottom: lowest point %r cm" % result["LowestPointCm"])
        if piece["Collision"] != "None":
            hull = bpy.data.objects.get("UCX_%s_01" % name)
            if hull is None:
                result["Problems"].append("no collision object UCX_%s_01" % name)
            else:
                result["HullDimensionsCm"] = world_size_cm(hull)
                if any(abs(a - b) > 0.05 for a, b in zip(result["HullDimensionsCm"], [piece["SizeX"], piece["SizeY"], piece["SizeZ"]])):
                    result["Problems"].append("hull size %r cm, expected the piece's box" % result["HullDimensionsCm"])
        results.append(result)
    return results


# ---------------------------------------------------------------------------- main


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="build_arena.py", description="Build, render and export the grey-box arena.")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--render", default=None)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--blend", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--layout", default=al.DEFAULT_LAYOUT_PATH)
    parser.add_argument("--kit", default=al.DEFAULT_KIT_PATH)
    parser.add_argument("--metrics", default=am.DEFAULT_METRICS_PATH)
    parser.add_argument("--preview-dir", default=None)
    args = parser.parse_args(argv)
    everything = args.all or not (args.render or args.export or args.blend or args.verify)
    views = ["overview", "topdown", "spawn", "kit", "hulls"]
    if args.render in (None, ""):
        args.views = views if everything else []
    elif args.render == "all":
        args.views = views
    elif args.render == "none":
        args.views = []
    else:
        args.views = [v.strip() for v in args.render.split(",") if v.strip()]
        unknown = [v for v in args.views if v not in views]
        if unknown:
            parser.error("unknown view(s): %s" % ", ".join(unknown))
    args.export = args.export or everything
    args.blend = args.blend or everything
    args.verify = args.verify or everything
    if args.quick:
        args.samples = min(args.samples, 8)
    return args


def layout_facts(layout: dict, metrics: am.Metrics, kit_file: dict) -> dict:
    """Numbers for the captions, from the layout checker (plain Python, same folder)."""
    import check_layout
    report = check_layout.check_layout(layout, al.load_json(al.DEFAULT_SCHEMA_PATH), metrics, kit_file)
    if report.errors:
        print("WARNING: check_layout.py reports %d errors for this layout; run it to see them." % len(report.errors))
    facts = dict(report.facts)
    facts.setdefault("FootprintX", layout["BoundsMaxX"] - layout["BoundsMinX"])
    facts.setdefault("FootprintY", layout["BoundsMaxY"] - layout["BoundsMinY"])
    facts.setdefault("SpawnDistance", 0.0)
    return facts


def main() -> int:
    global PREVIEW_DIR
    args = parse_args()
    if args.preview_dir:
        PREVIEW_DIR = os.path.abspath(args.preview_dir)
    layout, kit_file, metrics = al.load_json(args.layout), al.load_json(args.kit), am.load_metrics(args.metrics)
    facts = layout_facts(layout, metrics, kit_file)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    arena_scene = bpy.context.scene
    arena_scene.name = layout["Name"]
    kit_scene = bpy.data.scenes.new("Kit")
    for scene in (arena_scene, kit_scene):
        setup_render(scene, args.samples)

    materials = {name: make_material(name, entry["Colour"], floor_grid=name.endswith("Grey_Floor")) for name, entry in kit_file["Materials"].items()}
    materials["M_Preview_Figure"] = make_material("M_Preview_Figure", "#E8E8E8")
    materials["M_Preview_Ground"] = make_material("M_Preview_Ground", "#5E6166")
    materials["M_Preview_Hull"] = make_material("M_Preview_Hull", "#3DB7A4")
    materials["M_Preview_FloorPlain"] = make_material("M_Preview_FloorPlain", kit_file["Materials"]["MI_Arena_Grey_Floor"]["Colour"])

    meshes, kit_report = build_kit(kit_scene, kit_file, materials)
    parts = build_arena(arena_scene, layout, meshes, materials)
    parts["sun"] = add_light(arena_scene, parts["preview"], *SUN_DEFAULT)
    print("Built %d kit pieces and %d placements." % (len(meshes), len(parts["objects"])))
    problems = []
    for name, info in kit_report.items():
        if not info["Closed"] or info["LightmapChartsOverlap"] or not info["LightmapInsideUnitSquare"] or not info["PivotAtBottomCentre"]:
            problems.append("%s: mesh check failed: %r" % (name, info))
        for hull in info["Hulls"]:
            if not hull["HullConvex"] or not hull["HullClosed"]:
                problems.append("%s: hull check failed: %r" % (name, hull))
        print("  %-24s %4d verts %4d tris  lightmap charts %2d  hulls %s" % (
            name, info["Vertices"], info["Triangles"], info["LightmapCharts"], ", ".join("%d corners" % h["HullVertices"] for h in info["Hulls"]) or "none"))

    os.makedirs(PREVIEW_DIR, exist_ok=True)
    written = []
    if "overview" in args.views:
        written.append(render_overview(arena_scene, parts, layout, kit_file, facts, args.quick))
    if "topdown" in args.views:
        written.append(render_topdown(arena_scene, parts, layout, kit_file, facts, args.quick))
    if "spawn" in args.views:
        written.append(render_spawn_view(arena_scene, parts, layout, metrics, args.quick))
    if "kit" in args.views:
        written.append(render_kit_sheet(kit_file, meshes, materials, args.samples, args.quick))
    if "hulls" in args.views:
        written.append(render_kit_sheet(kit_file, meshes, materials, args.samples, args.quick, hulls=True))
    for path in written:
        print("Preview %s (%d KB)" % (os.path.relpath(path, REPO), os.path.getsize(path) // 1024))

    report = {"Schema": "arena-export-report", "Version": 1, "Blender": bpy.app.version_string, "Layout": layout["Name"],
              "FbxOptions": {k: (sorted(v) if isinstance(v, set) else v) for k, v in FBX_OPTIONS.items()}, "Kit": kit_report}
    if args.export:
        files = export_kit(kit_scene, kit_file, kit_report)
        report["Files"] = files
        for name, entry in files.items():
            problems += ["%s: %s" % (name, p) for p in entry["Problems"]]
        print("Exported %d FBX files to %s" % (len(files), os.path.relpath(EXPORT_DIR, REPO)))
    if args.blend:
        os.makedirs(SOURCE_DIR, exist_ok=True)
        blend_path = os.path.join(SOURCE_DIR, layout["Name"] + ".blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True, check_existing=False)
        backup = blend_path + "1"
        if os.path.exists(backup):
            os.remove(backup)
        print("Saved %s (%d KB)" % (os.path.relpath(blend_path, REPO), os.path.getsize(blend_path) // 1024))
    if args.verify:
        names = [n for n in ("SM_Arena_Ramp", "SM_Arena_Pillar") if os.path.exists(os.path.join(EXPORT_DIR, n + ".fbx"))]
        if len(names) < 2:
            problems.append("verify: the FBX files are missing; run with --export first")
        else:
            report["Reimport"] = verify_reimport(kit_file, names)
            for result in report["Reimport"]:
                problems += ["re-import of %s: %s" % (result["File"], p) for p in result["Problems"]]
                print("Re-imported %s: objects %s, size %s cm, hull %s cm" % (
                    result["File"], result["Objects"], result.get("DimensionsCm"), result.get("HullDimensionsCm")))
    report["Problems"] = problems
    if args.export:
        with open(os.path.join(EXPORT_DIR, "export_report.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    for problem in problems:
        print("PROBLEM: %s" % problem)
    print("RESULT: %s" % ("FAIL, %d problems" % len(problems) if problems else "OK"))
    return 1 if problems else 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
