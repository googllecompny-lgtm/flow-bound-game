"""Puts the exported art into a Blender scene and photographs it (Cycles, processor only).

Materials are built from manifest.json and the exported PNG files, meshes are read back from the exported FBX files,
and the yard is set up from yard.json, so a picture made here proves the data and not the scripts.
"""

from __future__ import annotations

import json
import math
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EXPORT = os.path.join(REPO, "Art", "Export", "Larch", "World")
SHOTS = os.environ.get("LARCH_SHOTS") or os.path.join(REPO, "docs", "art", "previews", "larch")      # the variable is for trying things out
SHRINK = float(os.environ.get("LARCH_SHRINK", "1"))
GLOW = {"orange": "#FFB05C", "blue": "#62B0FF"}


def lin(text):
    c = [int(text.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.max_bounces = 5
    c.diffuse_bounces = 3
    c.glossy_bounces = 2
    c.transmission_bounces = 0
    c.transparent_max_bounces = 4
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    sc.render.use_persistent_data = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return sc


class Kit:
    """Everything that manifest.json lists, loaded when it is first asked for."""

    def __init__(self, folder=EXPORT, haze=0.0, haze_colour=None, textures=None):
        self.folder = folder
        self.textures = textures or os.path.join(folder, "Textures")
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
            self.m = json.load(f)
        self.tex = {t["name"]: t for t in self.m["textures"]}
        self.mat = {t["name"]: t for t in self.m["materials"]}
        self.sm = {t["name"]: t for t in self.m["static_meshes"]}
        self.meshes, self.mats, self.haze, self.haze_colour = {}, {}, haze, haze_colour

    def image(self, name):
        img = bpy.data.images.get(name)
        if img is None:
            img = bpy.data.images.load(os.path.join(self.textures, name + ".png"))
            img.name = name
            img.colorspace_settings.name = "sRGB" if self.tex.get(name, {}).get("kind") in ("color", "emissive") else "Non-Color"
        return img

    def material(self, name, glow=None, power=6.0, suffix=""):
        key = (name, glow, suffix)
        if key in self.mats:
            return self.mats[key]
        d = self.mat[name]
        sc, ve, tx = d.get("scalars", {}), d.get("vectors", {}), d["textures"]
        m = bpy.data.materials.new(name + suffix + ("_" + glow if glow else ""))
        m.use_nodes = True
        nt = m.node_tree
        N, L = nt.nodes, nt.links.new
        b = N["Principled BSDF"]
        uv = N.new("ShaderNodeTexCoord")

        def scaled(k):
            mp = N.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (k, k, 1)
            L(uv.outputs["UV"], mp.inputs["Vector"])
            return mp.outputs[0]

        def img(n, vec):
            t = N.new("ShaderNodeTexImage")
            t.image = self.image(n)
            L(vec, t.inputs[0])
            return t.outputs[0]

        def split(c):
            s = N.new("ShaderNodeSeparateColor")
            L(c, s.inputs[0])
            return s.outputs

        def mul(a, col, f=1.0):
            x = N.new("ShaderNodeMix")
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            x.inputs[0].default_value = f
            L(a, x.inputs[6])
            if hasattr(col, "links"):
                L(col, x.inputs[7])
            else:
                x.inputs[7].default_value = tuple(col[:3]) + (1,)
            return x.outputs[2]

        def math_(op, a, bb):
            x = N.new("ShaderNodeMath")
            x.operation = op
            for i, q in enumerate((a, bb)):
                if hasattr(q, "links"):
                    L(q, x.inputs[i])
                else:
                    x.inputs[i].default_value = q
            return x.outputs[0]
        vec = scaled(sc.get("Tiling", 1.0))
        colour = img(tx["BaseColor"], vec)
        orm = split(img(tx["ORM"], vec))
        nrm = split(img(tx["Normal"], vec))
        rough = orm[1]
        if d["master"] == "Ground" and "Macro" in tx:
            mac = split(img(tx["Macro"], scaled(sc.get("MacroTiling", 0.03))))
            k = sc.get("MacroStrength", 1.0)
            level = math_("ADD", math_("MULTIPLY", math_("SUBTRACT", mac[0], 0.5), 0.9 * k), 1.0)
            comb = N.new("ShaderNodeCombineColor")
            warm = math_("MULTIPLY", math_("SUBTRACT", mac[2], 0.5), 0.22 * k)
            L(math_("ADD", level, warm), comb.inputs[0])
            L(level, comb.inputs[1])
            L(math_("SUBTRACT", level, warm), comb.inputs[2])
            colour = mul(colour, comb.outputs[0])
            x = N.new("ShaderNodeMix")
            x.data_type = "RGBA"
            L(math_("MULTIPLY", mac[1], 0.38 * k), x.inputs[0])
            L(colour, x.inputs[6])
            x.inputs[7].default_value = tuple(lin("#b9a98f")) + (1,)
            colour = x.outputs[2]
        tint = ve.get("Tint", [1, 1, 1, 1])
        if tuple(tint[:3]) != (1, 1, 1):
            colour = mul(colour, tint)
        colour = mul(colour, orm[0], 0.55)
        L(colour, b.inputs["Base Color"])
        rs = sc.get("RoughnessScale", 1.0)
        L(math_("MULTIPLY", rough, rs) if rs != 1 else rough, b.inputs["Roughness"])
        L(orm[2], b.inputs["Metallic"])
        comb = N.new("ShaderNodeCombineColor")
        L(nrm[0], comb.inputs[0])
        L(math_("SUBTRACT", 1.0, nrm[1]), comb.inputs[1])
        L(nrm[2], comb.inputs[2])
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = sc.get("NormalStrength", 1.0)
        L(comb.outputs[0], nm.inputs["Color"])
        L(nm.outputs[0], b.inputs["Normal"])
        if "Emissive" in tx:
            e = split(img(tx["Emissive"], vec))[0]
            if glow:
                b.inputs["Emission Color"].default_value = tuple(lin(GLOW[glow])) + (1,)
                L(math_("MULTIPLY", e, power), b.inputs["Emission Strength"])
        if d["master"] == "Cloth":
            tr = N.new("ShaderNodeBsdfTranslucent")
            L(colour, tr.inputs[0])
            mx = N.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = 0.28
            L(b.outputs[0], mx.inputs[1])
            L(tr.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
        else:
            surface = b.outputs[0]
        if self.haze > 0:
            # Air between the camera and the thing: warm towards the sun, cool away from it, and a skin of dust near the ground.
            warm, cool, sun = self.haze_colour
            cam = N.new("ShaderNodeCameraData").outputs["View Distance"]
            geo = N.new("ShaderNodeNewGeometry")
            pos = N.new("ShaderNodeSeparateXYZ")
            L(geo.outputs["Position"], pos.inputs[0])

            def fade(length):
                return math_("SUBTRACT", 1.0, math_("POWER", math.e, math_("MULTIPLY", cam, -1.0 / length)))
            low = math_("POWER", math.e, math_("MULTIPLY", math_("MAXIMUM", pos.outputs[2], 0.0), -1.0 / 2.2))
            dust = math_("MULTIPLY", math_("MULTIPLY", low, fade(70.0)), 0.20)
            f = math_("SUBTRACT", 1.0, math_("MULTIPLY", math_("SUBTRACT", 1.0, fade(self.haze)), math_("SUBTRACT", 1.0, dust)))
            dot = N.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            L(geo.outputs["Incoming"], dot.inputs[0])
            dot.inputs[1].default_value = tuple(-np.asarray(sun))
            mr = N.new("ShaderNodeMapRange")
            mr.interpolation_type = "SMOOTHSTEP"
            L(dot.outputs["Value"], mr.inputs[0])
            mr.inputs[1].default_value, mr.inputs[2].default_value = -0.6, 0.95
            cm = N.new("ShaderNodeMix")
            cm.data_type = "RGBA"
            L(mr.outputs[0], cm.inputs[0])
            cm.inputs[6].default_value = tuple(cool) + (1,)
            cm.inputs[7].default_value = tuple(warm) + (1,)
            lp = N.new("ShaderNodeLightPath")
            em = N.new("ShaderNodeEmission")
            L(cm.outputs[2], em.inputs[0])
            em.inputs[1].default_value = 1.0
            mx = N.new("ShaderNodeMixShader")
            L(math_("MULTIPLY", math_("MULTIPLY", f, 0.97), lp.outputs["Is Camera Ray"]), mx.inputs[0])
            L(surface, mx.inputs[1])
            L(em.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
        L(surface, N["Material Output"].inputs[0])
        self.mats[key] = m
        return m

    def mesh(self, name):
        """The mesh from its FBX file, in metres, with the materials of the manifest."""
        if name in self.meshes:
            return self.meshes[name]
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(self.folder, self.sm[name]["file"]))
        got = None
        for o in [o for o in bpy.data.objects if o not in before]:
            if o.name.startswith("UCX_"):
                bpy.data.objects.remove(o)
                continue
            me = o.data
            me.transform(o.matrix_world)
            for i, slot in enumerate(me.materials):
                me.materials[i] = self.material(slot.name.split(".")[0])
            got = me
            bpy.data.objects.remove(o)
        self.meshes[name] = got
        return got

    def put(self, name, matrix=None, glow=None, power=6.0):
        me = self.mesh(name)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        if glow:
            for i, s in enumerate(o.material_slots):
                s.link = "OBJECT"
                s.material = self.material(me.materials[i].name.split(".")[0], glow, power)
        if matrix is not None:
            from mathutils import Matrix
            o.matrix_world = Matrix(np.asarray(matrix).tolist())
        return o


def unreal_matrix(p):
    """The 4 x 4 Blender matrix of one yard.json placement (Unreal rotator, centimetres, y mirrored)."""
    cp, sp = math.cos(math.radians(p.get("Pitch", 0))), math.sin(math.radians(p.get("Pitch", 0)))
    cy, sy = math.cos(math.radians(p.get("Yaw", 0))), math.sin(math.radians(p.get("Yaw", 0)))
    cr, sr = math.cos(math.radians(p.get("Roll", 0))), math.sin(math.radians(p.get("Roll", 0)))
    rows = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                     [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]])        # rows are where x, y, z go
    s = np.diag([1.0, -1.0, 1.0])
    m = np.eye(4)
    m[:3, :3] = s @ rows.T @ s * p.get("Scale", 1.0)
    m[:3, 3] = [p["X"] / 100, -p["Y"] / 100, p["Z"] / 100]
    return m


def sky(sc, elevation=11.0, towards=60.0, strength=0.1, dust=2.2, sun=1.0, disc=True):
    """Physical sky with its own sun. towards: the compass direction of the sun, degrees from +x towards +y (Blender)."""
    w = bpy.data.worlds.new("Sky")
    sc.world = w
    w.use_nodes = True
    N = w.node_tree.nodes
    s = N.new("ShaderNodeTexSky")
    s.sky_type = "MULTIPLE_SCATTERING"
    s.sun_disc = disc
    s.sun_size = math.radians(0.6)
    s.sun_intensity = sun
    s.sun_elevation = math.radians(elevation)
    s.sun_rotation = math.radians(90 - towards)
    s.aerosol_density = dust
    s.air_density = 1.0
    s.altitude = 900
    w.node_tree.links.new(s.outputs[0], N["Background"].inputs[0])
    N["Background"].inputs[1].default_value = strength
    return s


def warm(sc, kelvin=7400):
    """White balance of the camera: higher is warmer, like a film made for shade."""
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = kelvin


def camera(sc, at, look, lens=35, name="Cam", focus=None, stop=None):
    from mathutils import Vector
    c = bpy.data.cameras.new(name)
    c.lens = lens
    c.clip_end = 20000
    o = bpy.data.objects.new(name, c)
    sc.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    if stop:
        c.dof.use_dof = True
        c.dof.focus_distance = focus
        c.dof.aperture_fstop = stop
    sc.camera = o
    return o


def shoot(sc, path, size, samples=64, limit_kb=None, exposure=0.0, quality=90):
    sc.cycles.samples = samples
    sc.view_settings.exposure = exposure
    r = sc.render
    r.resolution_x, r.resolution_y = (int(q * SHRINK) for q in size)
    r.resolution_percentage = 100
    crop = os.environ.get("LARCH_CROP")                      # x0,y0,x1,y1 as parts of the picture: a full-size look at one corner
    if crop:
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = (float(c) for c in crop.split(","))
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = quality
    r.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    while limit_kb and os.path.getsize(path) > limit_kb * 1000 and quality > 50:
        quality -= 5
        r.image_settings.quality = quality
        bpy.data.images["Render Result"].save_render(path, scene=sc)
    print("wrote", path, os.path.getsize(path) // 1000, "KB", flush=True)
