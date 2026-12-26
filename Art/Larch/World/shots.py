"""The pictures in docs/art/previews/larch/: how each scene is set up, lit and framed."""

from __future__ import annotations

import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import meshkit as mk
import preview as pv

KB = 690


def sun_vector(elevation, azimuth):
    e, a = math.radians(elevation), math.radians(azimuth)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def sky_colours(sc, azimuth, folder):
    """Photographs the empty sky just above the horizon, near the sun's side and away from it, for the haze."""
    keep = (sc.render.resolution_x, sc.render.resolution_y, sc.cycles.use_denoising)
    out = []
    path = os.path.join(folder, "_sky.exr")
    sc.cycles.use_denoising = False
    for turn in (38, 180):
        cam = pv.camera(sc, (0, 0, 2), (math.cos(math.radians(azimuth + turn)), math.sin(math.radians(azimuth + turn)), 2.12), 60, "Probe")
        sc.render.resolution_x, sc.render.resolution_y = 24, 8
        sc.cycles.samples = 4
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:]).reshape(8, 24, -1)[..., :3]
        out.append(np.median(px.reshape(-1, 3), axis=0))
        bpy.data.images.remove(img)
        bpy.data.objects.remove(cam)
    os.remove(path)
    sc.render.resolution_x, sc.render.resolution_y, sc.cycles.use_denoising = keep
    return out


def figure(at, yaw=0.0, name="Figure", stride=0.16):
    """A plain dark person of 182 cm, only for scale. at: Blender metres; yaw: Blender degrees, 0 faces +x."""
    g = mk.Geo()

    def limb(points, radii, n=14):
        p = mk.resample(points, 0.025)
        t = np.linspace(0, 1, len(p))
        r = np.interp(t, np.linspace(0, 1, len(radii)), radii)
        r = r * np.sqrt(np.clip(1 - np.clip(1 - t / 0.05, 0, 1) ** 2, 0.05, 1)) * np.sqrt(np.clip(1 - np.clip((t - 0.95) / 0.05, 0, 1) ** 2, 0.05, 1))
        mk.tube(g, p, r, n, "F", sharp=180)
    for s in (-1, 1):
        x = s * stride
        limb([(0.0, s * 0.085, 1.02), (0.0, s * 0.095, 0.93), (x * 0.55 + 0.05, s * 0.12, 0.50), (x - 0.02, s * 0.13, 0.09)], [0.10, 0.098, 0.078, 0.055, 0.050, 0.046])
        limb([(x - 0.08, s * 0.135, 0.045), (x + 0.02, s * 0.14, 0.05), (x + 0.17, s * 0.15, 0.032)], [0.04, 0.047, 0.035])
        limb([(0.0, s * 0.10, 1.47), (0.0, s * 0.19, 1.44), (-0.05 + 0.03 * s, s * 0.285, 1.17), (0.11 + 0.05 * s, s * 0.27, 0.96)], [0.06, 0.062, 0.050, 0.042, 0.034, 0.030])
        limb([(0.11 + 0.05 * s, s * 0.27, 0.97), (0.16 + 0.05 * s, s * 0.265, 0.90)], [0.034, 0.045, 0.030])
    limb([(0.0, 0, 0.84), (0.0, 0, 1.05), (0.01, 0, 1.30), (0.0, 0, 1.54)], [0.135, 0.135, 0.140, 0.160, 0.165, 0.12, 0.07], 20)
    limb([(0.0, 0, 1.44), (0.015, 0, 1.66)], [0.065, 0.055])
    limb([(0.02, 0, 1.575), (0.03, 0, 1.70), (0.025, 0, 1.82)], [0.055, 0.085, 0.092, 0.075], 18)
    mesh, _ = mk.to_mesh(g, name)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.035, 0.032, 0.030, 1)
    b.inputs["Roughness"].default_value = 0.8
    mesh.materials[0] = m
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (0, 0, math.radians(yaw))
    return o


def held(kit, at, yaw, names, glow, radius=0.62, high=0.98, power=5.0, spin=0.0):
    """Three pieces round a figure's waist, as the game shows them."""
    for k, n in enumerate(names):
        a = math.radians(yaw + 60 + 120 * k + spin)
        m = np.eye(4)
        m[:3, :3] = mk.rot([0, 0, 1], 50 * k + 20) @ mk.rot([1, 0.4, 0], 25 * k - 10)
        m[:3, 3] = [at[0] + radius * math.cos(a), at[1] + radius * math.sin(a), at[2] + high + 0.08 * math.sin(k * 2.1)]
        kit.put(n, m, glow, power)


def yard(out, exposure_sky=0.1, haze=1300.0, groups=("Play", "Near", "Far"), elevation=None):
    sc = pv.fresh()
    with open(os.path.join(out, "yard.json"), encoding="utf-8") as f:
        y = json.load(f)
    el = elevation or y["Sun"]["Elevation"]
    az = -y["Sun"]["Yaw"]
    pv.sky(sc, el, az, exposure_sky, dust=2.6)
    warm, cool = sky_colours(sc, az, out)
    kit = pv.Kit(out, haze=haze, haze_colour=(warm, cool, sun_vector(el, az)))
    for p in y["Placements"]:
        if p["Group"] in groups:
            kit.put(p["Mesh"], pv.unreal_matrix(p))
    return sc, kit, y


def hero(out, samples=0, size=(1920, 1080), name="world_hero.jpg", kb=KB):
    sc, kit, y = yard(out)
    at = (-2.6, 6.9, 0.0)
    figure(at, 200)
    held(kit, at, 200, ["SM_Piece_Burr"] * 3, "orange", spin=15)
    pv.warm(sc)
    pv.camera(sc, (3.5, 14.35, 0.58), (-13.0, 1.6, 1.75), 30, focus=9.6, stop=8)
    pv.shoot(sc, os.path.join(pv.SHOTS, name), size, samples or 72, kb, exposure=0.0)


def hero4k(out, samples=0):
    hero(out, samples or 48, (3840, 2160), "world_hero_4k.jpg", 3900)


def play(out, samples=0):
    sc, kit, y = yard(out)
    a, b = y["Spawns"]
    figure((a["X"] / 100, 0, 0), 0)
    held(kit, (a["X"] / 100, 0, 0), 0, ["SM_Piece_Burr"] * 3, "orange")
    figure((b["X"] / 100, 0, 0), 180, "FigureB")
    held(kit, (b["X"] / 100, 0, 0), 180, ["SM_Piece_Coal"] * 3, "blue")
    chest = 1.30
    pv.warm(sc)
    eye = (a["X"] / 100 - 3.30, -0.55, chest + 0.62)
    pv.camera(sc, eye, (eye[0] + 10, eye[1] + 0.05, eye[2] - 0.62), 21.5)
    pv.shoot(sc, os.path.join(pv.SHOTS, "world_play.jpg"), (1920, 1080), samples or 72, KB)


def ground(kit, size=30.0, mat="MI_Clay", z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.object
    me = o.data
    uv = me.uv_layers.active
    for l in me.loops:
        c = me.vertices[l.vertex_index].co
        uv.data[l.index].uv = (c.x, c.y)
    me.materials.append(kit.material(mat))
    return o


def pieces(out, samples=0):
    sc = pv.fresh()
    kit = pv.Kit(out)
    pv.sky(sc, 6.0, 122, 0.1, dust=2.5)
    ground(kit, 60)
    row = [("SM_Piece_Burr", -0.86, -0.02, 0.24, "orange", 8), ("SM_Piece_BurrOpen", -0.27, 0.05, 0.150, "orange", 0),
           ("SM_Piece_CoalLit", 0.36, 0.0, 0.112, "blue", 0), ("SM_Piece_Coal", 0.86, 0.02, 0.24, "blue", -14)]
    for n, x, yy, z, glow, lean in row:
        m = np.eye(4)
        m[:3, :3] = mk.rot([0, 0, 1], {"SM_Piece_Coal": 200, "SM_Piece_CoalLit": -28}.get(n, 24)) @ mk.rot([1, 0, 0], lean)
        m[:3, 3] = [x, yy, z]
        kit.put(n, m, glow, 2.6)
    pv.camera(sc, (0.0, -2.42, 1.12), (0.0, 0.03, 0.135), 47, focus=2.6, stop=11)
    pv.shoot(sc, os.path.join(pv.SHOTS, "world_pieces.jpg"), (1920, 900), samples or 96, KB, exposure=0.75)


def label(text, at, size=0.1, turn=(0, 0, 0)):
    c = bpy.data.curves.new(text, "FONT")
    c.body = text
    c.size = size
    c.align_x = "CENTER"
    o = bpy.data.objects.new(text, c)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    o.rotation_euler = turn
    m = bpy.data.materials.get("Label") or bpy.data.materials.new("Label")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.75, 0.75, 1)
    c.materials.append(m)


def plain(name, colour, size, z):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.object
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = tuple(colour) + (1,)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    o.data.materials.append(m)


def materials(out, samples=0):
    sc = pv.fresh()
    kit = pv.Kit(out)
    pv.sky(sc, 24, 215, 0.1, dust=1.2)
    plain("Desk", (0.10, 0.10, 0.10), 60, -0.031)
    names = ["MI_Clay", "MI_ClayFar", "MI_Dust", "MI_Stone", "MI_Rock", "MI_Talus", "MI_Wood", "MI_Brush", "MI_Canvas", "MI_CanvasPatch", "MI_ClothOrange", "MI_ClothBlue", "MI_Rope", "MI_Iron", "MI_CoalDead"]
    cols = 5
    for i, n in enumerate(names):
        x = (i % cols - (cols - 1) / 2) * 1.75
        yy = -(i // cols) * 2.05
        g = mk.Geo()
        k = 8.0 if n == "MI_ClayFar" else 1.0
        rope_like = 6.0 if n == "MI_Rope" else 1.0
        if n == "MI_CoalDead":
            k = 0.35
        v, f, s, fl = mk.solid_box((1.5, 1.7, 0.06), 0.012, 0.1)
        w = 0.5 if n in ("MI_Wood", "MI_Brush") else 1.0
        uv = mk.box_uv(fl, s) * [k * rope_like, k * w * rope_like]
        g.add(v + [x, yy, 0], f, uv, n)
        d, f = mk.ball(40)
        a = np.arctan2(d[:, 1], d[:, 0]) / mk.TAU
        fu = a[f]
        fu = np.where(fu - fu[:, :1] > 0.5, fu - 1, np.where(fu - fu[:, :1] < -0.5, fu + 1, fu))
        uv = np.stack([fu * mk.TAU * 0.46 * k * rope_like, (np.arcsin(np.clip(d[:, 2], -1, 1)) * 0.46 * k * w * rope_like)[f]], -1)
        g.add(d * 0.46 + [x, yy + 0.15, 0.49], f, uv, n, 180)
        mesh, slots = mk.to_mesh(g, "Sample" + n, {n: kit.material(n)})
        o = bpy.data.objects.new("Sample" + n, mesh)
        sc.collection.objects.link(o)
        label(n[3:], (x, yy - 0.76, 0.034), 0.13)
    pv.camera(sc, (0.0, -11.6, 6.9), (0.0, -2.0, 0.0), 40)
    pv.shoot(sc, os.path.join(pv.SHOTS, "world_materials.jpg"), (1920, 1280), samples or 64, KB, exposure=-0.55)


def props(out, samples=0):
    sc = pv.fresh()
    kit = pv.Kit(out, haze=0)
    pv.sky(sc, 16, 222, 0.1, dust=1.4)
    ground(kit, 120)
    rows = [
        (4.6, ["SM_Shelter", "SM_Hoist", "SM_WindbreakA", "SM_WindbreakB", "SM_WindbreakC", "SM_MarkerA", "SM_MarkerB"]),
        (0.4, ["SM_Sledge", "SM_StoneStack", "SM_Yard_Block", "SM_CrateA", "SM_CrateB", "SM_Barrel", "SM_StakeA", "SM_StakeB"]),
        (-2.2, ["SM_Yard_KerbA", "SM_Yard_KerbC", "SM_Yard_KerbD", "SM_BasketA", "SM_BasketB", "SM_RopeCoilA", "SM_BoulderB", "SM_StonesB", "SM_BrushA", "SM_BrushC", "SM_Hurdle", "SM_Yard_StripA"]),
    ]
    for yy, names in rows:
        wide = [kit.sm[n]["size_cm"][0] / 100 for n in names]
        gap = 0.55
        total = sum(wide) + gap * (len(names) - 1) + (1.1 if yy == 0.4 else 0)
        x = -total / 2
        for i, (n, w) in enumerate(zip(names, wide)):
            if yy == 0.4 and i == 3:
                figure((x + 0.35, yy - 0.2, 0), -100)
                x += 1.1
            me = kit.mesh(n)
            c = [v for v in (Vector(b) for b in bpy.data.objects.new("t", me).bound_box)]
            mid = (min(v.x for v in c) + max(v.x for v in c)) / 2
            m = np.eye(4)
            m[:3, 3] = [x + w / 2 - mid, yy, 0]
            if n.startswith("SM_Windbreak"):
                m[:3, :3] = mk.rot([0, 0, 1], 8)
            kit.put(n, m)
            x += w + gap
    pv.warm(sc, 7000)
    pv.camera(sc, (0, -16.2, 5.2), (0, 0.9, 1.15), 26.5)
    pv.shoot(sc, os.path.join(pv.SHOTS, "world_props.jpg"), (1920, 900), samples or 72, KB, exposure=-0.35)


SHOTS = {"hero": hero, "play": play, "pieces": pieces, "materials": materials, "props": props, "hero4k": hero4k}
