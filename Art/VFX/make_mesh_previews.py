"""Render labelled preview sheets of the effects-kit meshes (Cycles on CPU).

What it makes (in docs/art/previews/vfx/)
    vfx_06_meshes_uv_flow.jpg    every flow mesh wearing the UV debug texture, so
                                 the direction of U (the flow) can be seen
    vfx_07_meshes_eroded.jpg     the same meshes with a preview of the unlit
                                 masked master material (panning noise, erosion,
                                 vertex-colour fade), plus the debris pieces
    vfx_08_placeholder_assembly.jpg
                                 three neutral placeholders put together from
                                 the kit: a shot, an impact and a wind-up tell

How to run it (from the repository root; run make_textures.py first)

    <python with bpy> Art/VFX/make_mesh_previews.py
    blender --background --python Art/VFX/make_mesh_previews.py

The work has two stages. Stage 1 renders small pictures ("cells") with
Blender. Stage 2 arranges and labels them with Pillow. A Python that has both
bpy and Pillow does both in one go. A stock Blender has no Pillow, so there:

    blender --background --python Art/VFX/make_mesh_previews.py -- --render-only --cells SOME_DIR
    python3 Art/VFX/make_mesh_previews.py --compose-only --cells SOME_DIR

Options (after a lone "--" when started through Blender)
    --out DIR         folder for the sheets (default: docs/art/previews/vfx)
    --textures DIR    folder with the T_VFX_*.png files (default: Art/Export/VFX)
    --cells DIR       folder for the intermediate pictures (default: a temporary
                      folder that is removed afterwards)
    --samples N       Cycles samples per picture (default: 32)
    --render-only / --compose-only   run one stage only

Only the Cycles renderer on the CPU is used, with two render threads. The
preview materials are stand-ins built from Blender shader nodes. They follow
the recipe in docs/art/vfx-kit.md but they are not the Unreal material.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import kit_meshes as km  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "docs", "art", "previews", "vfx")
DEFAULT_TEXTURES = os.path.join(ROOT, "Art", "Export", "VFX")

CELL = (500, 375)            # pixels, mesh sheets
CELL_ASSEMBLY = (500, 520)   # pixels, assembly sheet
VIEW_DIR = (1.0, 1.0, -0.78)   # the camera looks this way (Blender axes): from behind, right and above
AMBER = (1.0, 0.52, 0.05)      # marks pivot and scale bar (colour carries information)
GAMEPLAY = (1.0, 1.0, 1.0)     # gameplay layer in the assembly sheet
DECOR = (0.36, 0.56, 0.95)     # decoration layer in the assembly sheet

# name: (texture, repeats along U, repeats along V, erosion threshold, pan along U)
ERODED_LOOK = {
    "SM_VFX_Ring": ("T_VFX_NoiseStreak_M", 0.5, 4, 0.32, 0.10),
    "SM_VFX_Disc": ("T_VFX_NoiseSoft_M", 1.0, 3, 0.30, 0.00),
    "SM_VFX_Tube": ("T_VFX_NoiseStreak_M", 1.0, 2, 0.38, 0.20),
    "SM_VFX_Dome": ("T_VFX_NoiseCells_M", 1.0, 3, 0.35, 0.00),
    "SM_VFX_Cone": ("T_VFX_NoiseStreak_M", 1.0, 2, 0.38, 0.30),
    "SM_VFX_SphereCore": ("T_VFX_NoiseSoft_M", 1.0, 2, 0.15, 0.00),
    "SM_VFX_TrailRibbon": ("T_VFX_NoiseStreak_M", 1.0, 1, 0.28, 0.00),
    "SM_VFX_TrailCross": ("T_VFX_NoiseStreak_M", 1.0, 1, 0.28, 0.00),
    "SM_VFX_Helix": ("T_VFX_NoiseStreak_M", 2.0, 1, 0.28, 0.00),
    "SM_VFX_Arc": ("T_VFX_NoiseStreak_M", 1.0, 1, 0.26, 0.00),
    "SM_VFX_BurstCross": ("T_VFX_NoiseSharp_M", 1.0, 1, 0.34, 0.00),
}
FLOW_MESHES = list(ERODED_LOOK)


def script_args(argv):
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    if argv and argv[0].endswith(".py"):
        return argv[1:]
    return []


# ==========================================================================
# Stage 1: render the cells (needs bpy)
# ==========================================================================
class Renderer:
    def __init__(self, textures_dir, cells_dir, samples):
        import bpy
        import make_meshes as mm
        self.bpy, self.mm = bpy, mm
        self.textures_dir = textures_dir
        self.cells_dir = cells_dir
        self.samples = samples
        self.kit = km.build_all()
        self.cells = []

    # -- scene ------------------------------------------------------------
    def new_scene(self, size):
        bpy = self.bpy
        scene = self.mm.empty_scene()
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = self.samples
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
        scene.cycles.transparent_max_bounces = 16
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 2
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.film_transparent = False
        try:
            scene.view_settings.view_transform = "Standard"
        except TypeError:
            pass
        world = bpy.data.worlds.new("PreviewWorld")
        if world.node_tree is None:
            world.use_nodes = True
        background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        background.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1.0)
        background.inputs["Strength"].default_value = 1.0
        scene.world = world
        self.images = {}
        return scene

    def image(self, name):
        if name not in self.images:
            path = os.path.join(self.textures_dir, name + ".png")
            if not os.path.exists(path):
                raise SystemExit(f"missing {path}; run Art/VFX/make_textures.py first")
            img = self.bpy.data.images.load(path)
            img.colorspace_settings.name = "Non-Color"
            self.images[name] = img
        return self.images[name]

    def material(self, name):
        mat = self.bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        mat.node_tree.nodes.clear()
        return mat, mat.node_tree.nodes, mat.node_tree.links

    def _emission_output(self, nodes, links, color_socket, strength_socket, keep_socket=None, color=None):
        """Emission that is dimmer on back faces; cut away where keep_socket is 0."""
        geo = nodes.new("ShaderNodeNewGeometry")
        back = nodes.new("ShaderNodeMath")
        back.operation = "MULTIPLY_ADD"                  # 1 - 0.55 * backfacing
        links.new(geo.outputs["Backfacing"], back.inputs[0])
        back.inputs[1].default_value = -0.55
        back.inputs[2].default_value = 1.0
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        links.new(back.outputs[0], strength.inputs[0])
        if strength_socket is None:
            strength.inputs[1].default_value = 1.0
        else:
            links.new(strength_socket, strength.inputs[1])
        emission = nodes.new("ShaderNodeEmission")
        if color_socket is not None:
            links.new(color_socket, emission.inputs["Color"])
        else:
            emission.inputs["Color"].default_value = (*color, 1.0)
        links.new(strength.outputs[0], emission.inputs["Strength"])
        out = nodes.new("ShaderNodeOutputMaterial")
        if keep_socket is None:
            links.new(emission.outputs[0], out.inputs["Surface"])
        else:
            clear = nodes.new("ShaderNodeBsdfTransparent")
            mix = nodes.new("ShaderNodeMixShader")
            links.new(keep_socket, mix.inputs[0])
            links.new(clear.outputs[0], mix.inputs[1])
            links.new(emission.outputs[0], mix.inputs[2])
            links.new(mix.outputs[0], out.inputs["Surface"])

    def debug_material(self, repeats_v=1):
        """The UV debug texture, unlit, repeated ``repeats_v`` times across V."""
        mat, nodes, links = self.material("Preview_Debug")
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = self.mm.UV_LAYER
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1.0, float(repeats_v), 1.0)
        links.new(uv.outputs["UV"], mapping.inputs["Vector"])
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = self.image("T_VFX_DebugFlow_M")
        tex.extension = "REPEAT"
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        self._emission_output(nodes, links, tex.outputs["Color"], None)
        return mat

    def fx_material(self, texture, tile_u, tile_v, erosion, pan_u=0.0, color=(0.82, 0.82, 0.82),
                    brightness=0.6, rim=0.9, edge_width=0.08, vertex_fade=1.0):
        """Stand-in for the master material, with the same arithmetic as the recipe:

            threshold = (erosion + (1 - vertex alpha) * vertex_fade) * 1.02
            kept      = noise - threshold          (the pixel is drawn where kept >= 0)
            rim       = (1 - clamp(kept / edge_width)) * clamp(threshold / edge_width)
        """
        mat, nodes, links = self.material("Preview_FX")
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = self.mm.UV_LAYER
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (tile_u, tile_v, 1.0)
        mapping.inputs["Location"].default_value = (pan_u, 0.0, 0.0)
        links.new(uv.outputs["UV"], mapping.inputs["Vector"])
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = self.image(texture)
        tex.extension = "REPEAT"
        links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        vcol = nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = self.mm.COLOR_LAYER
        threshold = nodes.new("ShaderNodeMath")
        threshold.operation = "MULTIPLY_ADD"             # alpha * (-1.02 fade) + 1.02 (erosion + fade)
        links.new(vcol.outputs["Alpha"], threshold.inputs[0])
        threshold.inputs[1].default_value = -1.02 * vertex_fade
        threshold.inputs[2].default_value = 1.02 * (erosion + vertex_fade)
        kept = nodes.new("ShaderNodeMath")
        kept.operation = "SUBTRACT"
        links.new(tex.outputs["Color"], kept.inputs[0])
        links.new(threshold.outputs[0], kept.inputs[1])
        keep = nodes.new("ShaderNodeMath")
        keep.operation = "GREATER_THAN"
        links.new(kept.outputs[0], keep.inputs[0])
        keep.inputs[1].default_value = -1e-6
        near_front = nodes.new("ShaderNodeMath")         # 1 - clamp(kept / edge_width), as (kept * -1/w) + 1
        near_front.operation = "MULTIPLY_ADD"
        near_front.use_clamp = True
        links.new(kept.outputs[0], near_front.inputs[0])
        near_front.inputs[1].default_value = -1.0 / edge_width
        near_front.inputs[2].default_value = 1.0
        eroding = nodes.new("ShaderNodeMath")            # clamp(threshold / edge_width)
        eroding.operation = "DIVIDE"
        eroding.use_clamp = True
        links.new(threshold.outputs[0], eroding.inputs[0])
        eroding.inputs[1].default_value = edge_width
        rim_amount = nodes.new("ShaderNodeMath")
        rim_amount.operation = "MULTIPLY"
        links.new(near_front.outputs[0], rim_amount.inputs[0])
        links.new(eroding.outputs[0], rim_amount.inputs[1])
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY_ADD"              # rim_amount * rim + brightness
        links.new(rim_amount.outputs[0], strength.inputs[0])
        strength.inputs[1].default_value = rim
        strength.inputs[2].default_value = brightness
        self._emission_output(nodes, links, None, strength.outputs[0], keep.outputs[0], color=color)
        return mat

    def facet_material(self):
        """Debris: unlit, the per-facet grey stored in the vertex colours."""
        mat, nodes, links = self.material("Preview_Facets")
        vcol = nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = self.mm.COLOR_LAYER
        dim = nodes.new("ShaderNodeValue")
        dim.outputs[0].default_value = 0.8               # keeps the lightest facets below pure white
        self._emission_output(nodes, links, vcol.outputs["Color"], dim.outputs[0])
        return mat

    def flat_material(self, color, name="Preview_Flat"):
        mat, nodes, links = self.material(name)
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (*color, 1.0)
        out = nodes.new("ShaderNodeOutputMaterial")
        links.new(emission.outputs[0], out.inputs["Surface"])
        return mat

    # -- objects ----------------------------------------------------------
    def add_mesh(self, name, material, location=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0)):
        obj = self.mm.build_object(self.kit[name])
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.location = location
        obj.scale = scale
        obj.rotation_euler = [math.radians(a) for a in rotation]
        obj.visible_diffuse = False      # unlit effects do not light the scene in these previews
        obj.visible_glossy = False
        obj.visible_shadow = False
        return obj

    def add_box(self, name, lo, hi, material):
        bpy = self.bpy
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        verts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                 (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.materials.append(material)
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.visible_diffuse = False
        obj.visible_shadow = False
        return obj

    def add_floor(self, z, half=8.0):
        """Unlit floor with 50 cm squares."""
        mat, nodes, links = self.material("Preview_Floor")
        coord = nodes.new("ShaderNodeTexCoord")
        checker = nodes.new("ShaderNodeTexChecker")
        checker.inputs["Scale"].default_value = 2.0            # two squares per metre
        checker.inputs["Color1"].default_value = (0.020, 0.020, 0.022, 1.0)
        checker.inputs["Color2"].default_value = (0.036, 0.036, 0.040, 1.0)
        links.new(coord.outputs["Object"], checker.inputs["Vector"])
        emission = nodes.new("ShaderNodeEmission")
        links.new(checker.outputs["Color"], emission.inputs["Color"])
        out = nodes.new("ShaderNodeOutputMaterial")
        links.new(emission.outputs[0], out.inputs["Surface"])
        # A hair below z so meshes lying on the ground do not flicker against it.
        # The tiny x/y offset keeps checker borders off exact zero.
        return self.add_box("Floor", (-half + 1e-4, -half + 1e-4, z - 0.012), (half, half, z - 0.006), mat)

    def add_scale_bar(self, start, z, length=1.0):
        """Amber bar on the floor, 100 cm long, running along X (forward)."""
        mat = self.flat_material(AMBER, "Preview_Amber")
        x, y = start
        self.add_box("ScaleBar", (x, y - 0.012, z - 0.004), (x + length, y + 0.012, z + 0.004), mat)
        for end in (x, x + length):
            self.add_box("ScaleBarEnd", (end - 0.008, y - 0.05, z - 0.004), (end + 0.008, y + 0.05, z + 0.004), mat)
        return (x + 0.5 * length, y, z)

    def add_figure(self):
        """Plain 180 cm stand-in figure (a rounded post with a ball on top), lit grey."""
        bpy = self.bpy
        mat = bpy.data.materials.new("Preview_Figure")
        if mat.node_tree is None:
            mat.use_nodes = True
        mat.node_tree.nodes.clear()
        diffuse = mat.node_tree.nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.inputs["Color"].default_value = (0.30, 0.30, 0.30, 1.0)
        out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(diffuse.outputs[0], out.inputs["Surface"])
        verts, faces = [], []
        seg = 24
        profile = [(0.0, 0.0), (0.15, 0.0), (0.17, 0.10), (0.17, 1.30), (0.14, 1.46), (0.06, 1.52)]
        head_r, head_z = 0.125, 1.675
        for k in range(9):
            a = math.pi * (0.92 - 0.92 * k / 8)                 # from the neck up to the crown
            profile.append((head_r * math.sin(a) if k < 8 else 0.0, head_z - head_r * math.cos(a)))
        for r, z in profile:
            for j in range(seg):
                ang = 2 * math.pi * j / seg
                verts.append((r * math.cos(ang), r * math.sin(ang), z))
        for i in range(len(profile) - 1):
            for j in range(seg):
                a, b = i * seg + j, i * seg + (j + 1) % seg
                faces.append((a, b, b + seg, a + seg))
        me = bpy.data.meshes.new("Figure")
        me.from_pydata(verts, [], faces)
        me.validate()
        me.shade_smooth()
        me.materials.append(mat)
        obj = bpy.data.objects.new("Figure180cm", me)
        bpy.context.scene.collection.objects.link(obj)
        return obj

    # -- camera and render ------------------------------------------------
    def add_camera(self, target, width_m):
        from mathutils import Vector
        bpy = self.bpy
        cam_data = bpy.data.cameras.new("PreviewCamera")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = width_m
        cam_data.clip_start, cam_data.clip_end = 0.1, 100.0
        cam = bpy.data.objects.new("PreviewCamera", cam_data)
        bpy.context.scene.collection.objects.link(cam)
        direction = Vector(VIEW_DIR).normalized()
        cam.location = Vector(target) - direction * 20.0
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.camera = cam
        bpy.context.view_layer.update()
        return cam

    def project(self, cam, point):
        """World point -> pixel position in the rendered picture."""
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector
        scene = self.bpy.context.scene
        v = world_to_camera_view(scene, cam, Vector(point))
        return [round(v.x * scene.render.resolution_x, 1), round((1.0 - v.y) * scene.render.resolution_y, 1)]

    def render(self, cell_id, sheet, cam, info):
        scene = self.bpy.context.scene
        path = os.path.join(self.cells_dir, cell_id + ".png")
        scene.render.filepath = path
        self.bpy.ops.render.render(write_still=True)
        origin = self.project(cam, (0, 0, 0))
        axes = {}
        for label, tip in (("X forward", (0.3, 0, 0)), ("Y right", (0, -0.3, 0)), ("Z up", (0, 0, 0.3))):
            p = self.project(cam, tip)
            axes[label] = [p[0] - origin[0], p[1] - origin[1]]
        info.update({"id": cell_id, "sheet": sheet, "file": os.path.basename(path), "axes": axes})
        self.cells.append(info)
        print(f"rendered {cell_id}")

    # -- the cells --------------------------------------------------------
    def mesh_cell(self, name, sheet):
        data = self.kit[name]
        lo, hi = data.bounds()
        self.new_scene(CELL)
        repeats = 1
        if sheet == "06":
            # On meshes that wrap around an axis one copy of the debug texture would be
            # stretched right round, so repeat it until its squares are roughly square.
            if data.closed_v:
                along, across = data.uv_scale()
                repeats = max(1, int(round(across / along)))
            mat = self.debug_material(repeats)
        else:
            look = ERODED_LOOK[name]
            mat = self.fx_material(look[0], look[1], look[2], look[3], pan_u=look[4])
        self.add_mesh(name, mat)
        floor_z = min(0.0, float(lo[2]) / 100.0)
        self.add_floor(floor_z)
        # Bar on the right-hand side of the mesh (Unreal +Y is Blender -Y), running forward.
        bar_y = -(float(hi[1]) / 100.0 + 0.16)
        bar_x = 0.5 * float(lo[0] + hi[0]) / 100.0 - 0.5
        bar_mid = self.add_scale_bar((bar_x, bar_y), floor_z)
        centre = [0.5 * float(lo[k] + hi[k]) / 100.0 for k in range(3)]
        target = (centre[0], -centre[1] - 0.08, centre[2] - 0.05)
        cam = self.add_camera(target, 2.25)
        info = {
            "name": name,
            "triangles": data.triangle_count,
            "size_cm": [round(float(v), 1) for v in (hi - lo)],
            "flow": data.flow,
            "fade": data.fade,
            "purpose": data.purpose,
            "debug_repeats_v": repeats,
            "pivot_px": self.project(cam, (0, 0, 0)),
            "bar_px": self.project(cam, bar_mid),
        }
        self.render(f"{sheet}_{name}", sheet, cam, info)

    def debris_cell(self, sheet):
        self.new_scene(CELL)
        mat = self.facet_material()
        names = [f"SM_VFX_Debris{spec[0]}" for spec in km.DEBRIS_SPECS]
        for i, name in enumerate(names):
            row, col = divmod(i, 3)
            self.add_mesh(name, mat, location=(0.22 - row * 0.42, -(col - 1) * 0.42, 0.10))
        self.add_floor(0.0)
        bar_mid = self.add_scale_bar((-0.5, -0.70), 0.0)
        cam = self.add_camera((0.0, -0.06, 0.05), 1.7)
        info = {
            "name": "SM_VFX_Debris01 to 06",
            "triangles": sum(self.kit[n].triangle_count for n in names),
            "triangles_each": [self.kit[n].triangle_count for n in names],
            "sizes_cm": [km.DEBRIS_SPECS[i][4] for i in range(len(names))],
            "bar_px": self.project(cam, bar_mid),
        }
        self.render(f"{sheet}_Debris", sheet, cam, info)

    def assembly_shot(self, sheet):
        self.new_scene(CELL_ASSEMBLY)
        height = 1.2
        core = self.fx_material("T_VFX_NoiseSoft_M", 1, 2, 0.0, color=GAMEPLAY, brightness=1.0, rim=0.0)
        trail = self.fx_material("T_VFX_NoiseStreak_M", 1, 1, 0.26, color=DECOR)
        shell = self.fx_material("T_VFX_NoiseStreak_M", 1, 2, 0.45, pan_u=0.3, color=DECOR)
        self.add_mesh("SM_VFX_SphereCore", core, location=(0, 0, height), scale=(0.3, 0.3, 0.3))
        self.add_mesh("SM_VFX_TrailCross", trail, location=(-0.05, 0, height), scale=(1.7, 1.5, 1.5))
        # Cone turned round (yaw 180 degrees): tip ahead of the core, opening backwards around it.
        self.add_mesh("SM_VFX_Cone", shell, location=(0.26, 0, height), scale=(0.7, 0.5, 0.5), rotation=(0, 0, 180))
        self.add_floor(0.0)
        bar_mid = self.add_scale_bar((-1.0, -0.5), 0.0)
        cam = self.add_camera((-0.55, -0.1, 0.72), 2.5)
        info = {
            "title": "Placeholder shot (flying forward, 120 cm above the ground)",
            "lines": ["Gameplay layer (white): SM_VFX_SphereCore scaled to the hit size, 30 cm across here.",
                      "Decoration (blue): SM_VFX_TrailCross behind it, and SM_VFX_Cone turned round as a shell; "
                      "both with streak noise panning backward."],
            "bar_px": self.project(cam, bar_mid),
        }
        self.render(f"{sheet}_Shot", sheet, cam, info)

    def assembly_impact(self, sheet):
        self.new_scene(CELL_ASSEMBLY)
        # The straight ramp as the mask: erosion 0.7 keeps only the outer part of the band, a thin crisp rim.
        ring = self.fx_material("T_VFX_GradLinear_M", 1, 1, 0.70, color=GAMEPLAY, brightness=1.0, rim=0.0)
        dome = self.fx_material("T_VFX_NoiseCells_M", 1, 3, 0.52, color=DECOR)
        burst = self.fx_material("T_VFX_NoiseSharp_M", 1, 1, 0.34, color=DECOR)
        facets = self.facet_material()
        self.add_mesh("SM_VFX_Ring", ring, scale=(2.4, 2.4, 1.0))
        self.add_mesh("SM_VFX_Dome", dome, scale=(1.5, 1.5, 1.5))
        for k in range(5):
            yaw = 20 + 72 * k
            self.add_mesh("SM_VFX_BurstCross", burst, location=(0, 0, 0.12), scale=(1.25, 1.0, 1.0),
                          rotation=(0, -38, yaw))
        import numpy as np
        rng = np.random.default_rng(8801)
        for i, spec in enumerate(km.DEBRIS_SPECS):
            ang = 2 * math.pi * (i + 0.35) / len(km.DEBRIS_SPECS)
            dist = 0.85 + 0.35 * float(rng.random())
            self.add_mesh(f"SM_VFX_Debris{spec[0]}", facets,
                          location=(dist * math.cos(ang), dist * math.sin(ang), 0.55 + 0.6 * float(rng.random())),
                          rotation=tuple(float(v) for v in rng.uniform(0, 360, 3)))
        self.add_floor(0.0)
        bar_mid = self.add_scale_bar((-0.5, -1.45), 0.0)
        cam = self.add_camera((0.0, -0.05, 0.42), 3.5)
        info = {
            "title": "Placeholder impact (on the ground, part-way through its life)",
            "lines": ["Gameplay layer (white): SM_VFX_Ring scaled to the damage radius, 120 cm here, thinned to a "
                      "rim with T_VFX_GradLinear_M as its mask.",
                      "Decoration (blue and grey): SM_VFX_Dome eroding with cell noise, five SM_VFX_BurstCross, "
                      "and the six debris pieces as mesh particles."],
            "bar_px": self.project(cam, bar_mid),
        }
        self.render(f"{sheet}_Impact", sheet, cam, info)

    def assembly_windup(self, sheet):
        self.new_scene(CELL_ASSEMBLY)
        rim = self.fx_material("T_VFX_GradLinear_M", 1, 1, 0.70, color=GAMEPLAY, brightness=1.0, rim=0.0)
        fill = self.fx_material("T_VFX_NoiseSoft_M", 1, 3, 0.0, color=GAMEPLAY, brightness=0.16, rim=0.0)
        helix = self.fx_material("T_VFX_NoiseStreak_M", 2, 1, 0.22, color=DECOR)
        tube = self.fx_material("T_VFX_NoiseStreak_M", 1, 3, 0.62, pan_u=0.2, color=DECOR)
        self.add_figure()
        self.add_mesh("SM_VFX_Disc", fill, scale=(2.2, 2.2, 1.0))
        self.add_mesh("SM_VFX_Ring", rim, location=(0, 0, 0.004), scale=(2.2, 2.2, 1.0))
        self.add_mesh("SM_VFX_Helix", helix, scale=(1.3, 1.3, 1.9))
        self.add_mesh("SM_VFX_Tube", tube, scale=(1.7, 1.7, 1.1))
        self.add_floor(0.0)
        bar_mid = self.add_scale_bar((-0.5, -1.35), 0.0)
        cam = self.add_camera((0.0, -0.05, 0.86), 3.5)
        info = {
            "title": "Placeholder wind-up tell (around a 180 cm stand-in figure)",
            "lines": ["Gameplay layer (white and grey): a dim SM_VFX_Disc and a thin SM_VFX_Ring rim as a ground marker "
                      "with the radius of the coming attack, 110 cm here.",
                      "Decoration (blue): SM_VFX_Helix climbing round the figure and a faint, heavily eroded SM_VFX_Tube."],
            "bar_px": self.project(cam, bar_mid),
        }
        self.render(f"{sheet}_WindUp", sheet, cam, info)

    def run(self):
        os.makedirs(self.cells_dir, exist_ok=True)
        for sheet in ("06", "07"):
            for name in FLOW_MESHES:
                self.mesh_cell(name, sheet)
        self.debris_cell("07")
        self.assembly_shot("08")
        self.assembly_impact("08")
        self.assembly_windup("08")
        with open(os.path.join(self.cells_dir, "cells.json"), "w", encoding="utf-8") as handle:
            json.dump({"eroded_look": ERODED_LOOK, "samples": self.samples, "cells": self.cells}, handle, indent=1)


# ==========================================================================
# Stage 2: arrange and label (needs Pillow)
# ==========================================================================
def compose(cells_dir, out_dir, textures_dir):
    from PIL import Image, ImageDraw
    import make_texture_previews as tp

    with open(os.path.join(cells_dir, "cells.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    cells = data["cells"]
    amber = tp.MARK
    os.makedirs(out_dir, exist_ok=True)

    def load_cell(cell):
        return Image.open(os.path.join(cells_dir, cell["file"])).convert("RGB")

    def mark_bar(draw, cell):
        x, y = cell["bar_px"]
        draw.text((x + 8, y + 6), "100 cm", font=tp.F_NOTE, fill=amber)

    def mark_pivot(draw, cell):
        x, y = cell["pivot_px"]
        draw.ellipse([x - 6, y - 6, x + 6, y + 6], outline=(20, 20, 20), width=2, fill=amber)

    def draw_axes(draw, cell, corner):
        cx, cy = corner
        for label, (dx, dy) in cell["axes"].items():
            draw.line([cx, cy, cx + dx, cy + dy], fill=(210, 210, 215), width=2)
            draw.text((cx + dx * 1.18 - 8, cy + dy * 1.18 - 8), label.split()[0], font=tp.F_TINY, fill=(210, 210, 215))

    def mesh_sheet(sheet_id, filename, title, subtitle, note_for, extra_cell=None):
        mine = [c for c in cells if c["sheet"] == sheet_id]
        sheet = tp.Sheet(title, subtitle, 2600)
        w, h = CELL
        gap_x, left = 20, 30
        row_h = h + 30 + 12 + 4 * 18 + 16
        slots = list(mine)
        for i, cell in enumerate(slots):
            x = left + (i % 3) * (w + gap_x)
            y = sheet.top + (i // 3) * row_h
            pic = load_cell(cell)
            draw = ImageDraw.Draw(pic)
            mark_bar(draw, cell)
            if "pivot_px" in cell:
                mark_pivot(draw, cell)
            draw_axes(draw, cell, (46, h - 40))
            sheet.cell(x, y, pic, cell["name"], note_for(cell))
        if extra_cell is not None:
            i = len(slots)
            x = left + (i % 3) * (w + gap_x)
            y = sheet.top + (i // 3) * row_h
            extra_cell(sheet, x, y, w, h)
        sheet.footer("Made by Art/VFX/make_mesh_previews.py with Blender's Cycles renderer. Preview materials are stand-ins, not the Unreal material.")
        return sheet.save(os.path.join(out_dir, filename))

    def size_text(cell):
        sx, sy, sz = cell["size_cm"]
        return f"{cell['triangles']} triangles. Size {sx:g} x {sy:g} x {sz:g} cm (forward x sideways x up)."

    # ---- sheet 06: UV flow ------------------------------------------------
    def legend(sheet, x, y, w, h):
        sheet.draw.text((x, y), "How to read these pictures", font=tp.F_LABEL, fill=tp.TEXT)
        py = y + 30
        sheet.draw.rectangle([x - 1, py - 1, x + w, py + h], outline=(90, 90, 95), fill=tp.PANEL)
        swatch = Image.open(os.path.join(textures_dir, "T_VFX_DebugFlow_M.png")).convert("RGB").resize((150, 150), Image.NEAREST)
        sheet.img.paste(swatch, (x + 16, py + 16))
        lines = ["The texture on every mesh is T_VFX_DebugFlow_M (left).",
                 "Arrows point the way U grows: the direction a panning texture travels. They get brighter towards U = 1.",
                 "White bar: U = 0, where the flow starts.",
                 "Solid line: V = 0. Dashed line: V = 1.",
                 "On round meshes it is repeated around the axis so the arrows stay readable.",
                 ]
        ty = py + 16
        for line in lines:
            for part in tp.wrap_lines(sheet.draw, line, tp.F_NOTE, w - 200):
                sheet.draw.text((x + 184, ty), part, font=tp.F_NOTE, fill=tp.TEXT)
                ty += 18
            ty += 5
        ty = max(ty, py + 180) + 6
        sheet.draw.ellipse([x + 20, ty + 2, x + 32, ty + 14], fill=amber, outline=(20, 20, 20))
        sheet.draw.text((x + 44, ty), "Amber dot: the pivot, the point the mesh is placed by.", font=tp.F_NOTE, fill=tp.TEXT)
        ty += 26
        sheet.draw.line([x + 16, ty + 9, x + 36, ty + 9], fill=amber, width=4)
        sheet.draw.text((x + 44, ty), "Amber bar: 100 cm, lying on the floor, pointing forward.", font=tp.F_NOTE, fill=tp.TEXT)
        ty += 26
        more = ["Floor squares are 50 cm. Same camera and scale in every picture; no perspective.",
                "Axes are Unreal's: X forward, Y right, Z up. Back faces are drawn darker."]
        for line in more:
            for part in tp.wrap_lines(sheet.draw, line, tp.F_NOTE, w - 32):
                sheet.draw.text((x + 16, ty), part, font=tp.F_NOTE, fill=tp.TEXT)
                ty += 18
            ty += 5
        sheet.bottom = max(sheet.bottom, py + h + 12)

    sizes = [mesh_sheet(
        "06", "vfx_06_meshes_uv_flow.jpg",
        "Effects kit: meshes and their UV flow",
        "Eleven effect meshes, each wearing the UV debug texture. U runs along the flow (the way a texture will scroll), "
        "V runs across it or around the axis; both go from 0 to 1 once over the whole mesh.",
        lambda c: [size_text(c), c["flow"]] + ([f"Debug texture repeated {c['debug_repeats_v']} times around."]
                                               if c.get("debug_repeats_v", 1) > 1 else []),
        extra_cell=legend)]

    # ---- sheet 07: eroded look -------------------------------------------
    def eroded_notes(cell):
        if cell["id"].endswith("Debris"):
            each = ", ".join(str(t) for t in cell["triangles_each"])
            longest = ", ".join(f"{s:g}" for s in cell["sizes_cm"])
            return [f"Six convex pieces: {each} triangles; longest sides {longest} cm.",
                    "Shown unlit with the grey per facet stored in their vertex colours. Pivot at the centre of volume."]
        tex, tu, tv, erosion, _pan = data["eroded_look"][cell["name"]]
        return [f"{tex}, repeated {tu:g} x {tv:g}, erosion {erosion:g}.", "Vertex-colour fade: " + cell["fade"]]

    sizes.append(mesh_sheet(
        "07", "vfx_07_meshes_eroded.jpg",
        "Effects kit: meshes with the erosion material (preview)",
        "The same meshes as solid, unlit shapes with holes cut by a noise texture, the way the master material will draw "
        "them. Where a mesh has a vertex-colour fade, that end breaks up first. White rim = the erosion front.",
        eroded_notes))

    # ---- sheet 08: assembly ----------------------------------------------
    mine = [c for c in cells if c["sheet"] == "08"]
    sheet = tp.Sheet("Effects kit: three placeholders assembled from the kit",
                     "Not designed effects: stand-ins that show how kit pieces stack. White = gameplay layer (shows the "
                     "real hit shape, same on every quality setting). Blue = decoration layer (may be reduced or "
                     "switched off). Floor squares are 50 cm; the amber bar is 100 cm.",
                     1400)
    w, h = CELL_ASSEMBLY
    for i, cell in enumerate(mine):
        x = 30 + i * (w + 20)
        pic = load_cell(cell)
        draw = ImageDraw.Draw(pic)
        mark_bar(draw, cell)
        draw_axes(draw, cell, (46, h - 40))
        sheet.cell(x, sheet.top, pic, cell["title"].split(" (")[0], ["(" + cell["title"].split(" (")[1]] + cell["lines"])
    sheet.footer("Made by Art/VFX/make_mesh_previews.py. Assembly steps for Unreal are in docs/art/vfx-kit.md; they have not been tried in the engine.")
    sizes.append(sheet.save(os.path.join(out_dir, "vfx_08_placeholder_assembly.jpg")))
    return max(sizes) <= 400_000


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render preview sheets of the effects-kit meshes.")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--textures", default=DEFAULT_TEXTURES)
    parser.add_argument("--cells", default=None)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--render-only", action="store_true")
    parser.add_argument("--compose-only", action="store_true")
    args = parser.parse_args(script_args(sys.argv if argv is None else argv))

    temporary = args.cells is None
    cells_dir = tempfile.mkdtemp(prefix="vfx_cells_") if temporary else os.path.abspath(args.cells)
    ok = True
    try:
        if not args.compose_only:
            Renderer(os.path.abspath(args.textures), cells_dir, args.samples).run()
        can_compose = not args.render_only
        if can_compose:
            try:
                import PIL  # noqa: F401
            except ImportError:
                can_compose = False
                temporary = False
                print("Pillow is not available in this Python. Finish with:\n"
                      f"    python3 Art/VFX/make_mesh_previews.py --compose-only --cells {cells_dir}")
        if can_compose:
            ok = compose(cells_dir, os.path.abspath(args.out), os.path.abspath(args.textures))
    finally:
        if temporary and not args.render_only:
            shutil.rmtree(cells_dir, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
