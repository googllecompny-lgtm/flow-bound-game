"""Checks what the World track has written, against docs/game/ASSET-CONTRACT.md.

    python Art/Larch/World/check_world.py            files, names, places (no Blender needed)
    python Art/Larch/World/check_world.py --fbx      also reads some FBX files back into an empty scene (needs bpy)
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EXPORT = os.path.join(REPO, "Art", "Export", "Larch", "World")
KINDS = {"color", "normal", "orm", "mask", "emissive"}
MASTERS = {"Surface", "Cloth", "Skin", "Hair", "Eye", "Piece", "Ground"}
PIECES = ["SM_Piece_Burr", "SM_Piece_BurrOpen", "SM_Piece_Coal", "SM_Piece_CoalLit"]


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(26)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def check(out=EXPORT):
    bad, notes = [], []
    with open(os.path.join(out, "manifest.json"), encoding="utf-8") as f:
        m = json.load(f)
    textures = {t["name"]: t for t in m["textures"]}
    materials = {t["name"]: t for t in m["materials"]}
    meshes = {t["name"]: t for t in m["static_meshes"]}
    total = 0
    for n, t in textures.items():
        path = os.path.join(out, t["file"])
        if not os.path.isfile(path):
            bad.append("texture file missing: " + t["file"])
            continue
        total += os.path.getsize(path)
        size = png_size(path)
        if size != (t["size"], t["size"]):
            bad.append("%s is %s, the manifest says %d" % (n, size, t["size"]))
        if t["kind"] not in KINDS:
            bad.append("%s has the unknown kind %s" % (n, t["kind"]))
    wanted = {"BaseColor": "color", "Normal": "normal", "ORM": "orm", "Emissive": "emissive", "Macro": "mask", "Height": "mask"}
    for n, t in materials.items():
        if t["master"] not in MASTERS:
            bad.append("%s uses the unknown master %s" % (n, t["master"]))
        if t["master"] == "Piece" and "Emissive" not in t["textures"]:
            bad.append(n + " is a piece without a glow mask")
        for slot, name in t["textures"].items():
            if name not in textures:
                bad.append("%s: texture %s is not in the manifest" % (n, name))
            elif textures[name]["kind"] != wanted[slot]:
                bad.append("%s: %s is of kind %s" % (n, name, textures[name]["kind"]))
    used, fbx = set(), 0
    for n, t in meshes.items():
        path = os.path.join(out, t["file"])
        if not os.path.isfile(path):
            bad.append("mesh file missing: " + t["file"])
            continue
        mb = os.path.getsize(path) / 1e6
        fbx += mb
        if mb > 60:
            bad.append("%s is %.0f MB" % (n, mb))
        for s in t["slots"]:
            used.add(s)
            if s not in materials:
                bad.append("%s: material %s is not in the manifest" % (n, s))
        if t["collision"] == "hulls" and not t["hulls"]:
            bad.append(n + " should have hulls and has none")
    for n in PIECES:
        if n not in meshes:
            bad.append("piece missing: " + n)
    with open(os.path.join(out, "yard.json"), encoding="utf-8") as f:
        y = json.load(f)
    if y["Schema"] != "larch-yard" or y["Version"] != 1 or y["Units"] != "cm":
        bad.append("yard.json: wrong header")
    places = y["Placements"]
    if not 150 <= len(places) <= 500:
        bad.append("yard.json has %d placements" % len(places))
    seen = set()
    tris = 0
    blocks = []
    for i, p in enumerate(places):
        missing = {"Mesh", "X", "Y", "Z", "Pitch", "Yaw", "Roll", "Scale", "Blocks", "Group"} - set(p)
        if missing:
            bad.append("placement %d lacks %s" % (i, sorted(missing)))
            continue
        if p["Mesh"] not in meshes:
            bad.append("placement %d: mesh %s is not in the manifest" % (i, p["Mesh"]))
            continue
        seen.add(p["Mesh"])
        tris += meshes[p["Mesh"]]["triangles"]
        if p["Group"] not in ("Play", "Near", "Far"):
            bad.append("placement %d: group %s" % (i, p["Group"]))
        if not all(math.isfinite(p[k]) for k in ("X", "Y", "Z", "Pitch", "Yaw", "Roll", "Scale")):
            bad.append("placement %d: a value is not a number" % i)
        if p["Mesh"] == "SM_Yard_Block":
            blocks.append(p)
        inside = max(abs(p["X"]) - 1800, abs(p["Y"]) - 1300, (abs(p["X"]) + abs(p["Y"]) - 2600) / math.sqrt(2)) < -10
        if inside and p["Mesh"] not in ("SM_Yard_Ground", "SM_Yard_Flats", "SM_Far_Flats", "SM_Yard_Block", "SM_Dust_P", "SM_Dust_A", "SM_Dust_B") and not p["Mesh"].startswith("SM_Yard_Strip"):
            bad.append("placement %d: %s stands on the fighting ground at %.0f, %.0f" % (i, p["Mesh"], p["X"], p["Y"]))
    if len(blocks) != 2 or abs(blocks[0]["X"] + blocks[1]["X"]) > 1 or abs(blocks[0]["Y"] + blocks[1]["Y"]) > 1 or abs((blocks[0]["Yaw"] - blocks[1]["Yaw"]) % 360 - 180) > 0.1:
        bad.append("the two blocks are not half-turn symmetric")
    for s in y["Spawns"]:
        side = 1 if s["Id"] == "A" else -1
        if not any(b["Y"] * side > 0 and b["X"] * side < 0 for b in blocks):
            bad.append("no block near the right hand of " + s["Id"])
    idle = sorted(set(meshes) - seen - set(PIECES))
    if idle:
        notes.append("meshes in no placement: " + ", ".join(idle))
    print("textures %d (%.0f MB), materials %d, meshes %d (%.0f MB), placements %d, triangles placed %.1f million"
          % (len(textures), total / 1e6, len(materials), len(meshes), fbx, len(places), tris / 1e6))
    if total > 700e6:
        bad.append("textures take %.0f MB" % (total / 1e6))
    for n in notes:
        print("note:", n)
    for b in bad:
        print("PROBLEM:", b)
    print("check_world: %s" % ("%d problems" % len(bad) if bad else "ok"))
    return bad


def check_fbx(out=EXPORT, names=("SM_Yard_Ground", "SM_Yard_KerbA", "SM_Yard_Block", "SM_Piece_Burr", "SM_Piece_CoalLit", "SM_Windbreak" + "A")):
    """Reads files back into an empty scene and compares them with the manifest."""
    import bpy
    import numpy as np
    from mathutils import Vector
    with open(os.path.join(out, "manifest.json"), encoding="utf-8") as f:
        meshes = {t["name"]: t for t in json.load(f)["static_meshes"]}
    bad = []
    for n in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=os.path.join(out, meshes[n]["file"]))
        bpy.context.view_layer.update()
        o = bpy.data.objects.get(n)
        if o is None:
            bad.append("%s: no object of that name" % n)
            continue
        hulls = sorted(q.name for q in bpy.data.objects if q.name.startswith("UCX_"))
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = [min(p[a] for p in pts) * 100 for a in range(3)]
        hi = [max(p[a] for p in pts) * 100 for a in range(3)]
        size = [h - l for l, h in zip(lo, hi)]
        slots = [m.name for m in o.data.materials]
        uv = o.data.uv_layers.active
        flat = np.empty(len(o.data.loops) * 2, np.float32)
        uv.uv.foreach_get("vector", flat)
        if any(abs(a - b) > 0.2 for a, b in zip(size, meshes[n]["size_cm"])):
            bad.append("%s: size %s, manifest %s" % (n, size, meshes[n]["size_cm"]))
        if slots != meshes[n]["slots"]:
            bad.append("%s: slots %s, manifest %s" % (n, slots, meshes[n]["slots"]))
        if len(hulls) != meshes[n]["hulls"] or any(h != "UCX_%s_%02d" % (n, i + 1) for i, h in enumerate(hulls)):
            bad.append("%s: hulls %s" % (n, hulls))
        if not np.isfinite(flat).all() or float(np.ptp(flat)) < 1e-3:
            bad.append(n + ": UVs are broken")
        for h in hulls:
            q = bpy.data.objects[h]
            hp = [q.matrix_world @ Vector(c) for c in q.bound_box]
            print("    %s z %.1f to %.1f" % (h, min(p.z for p in hp) * 100, max(p.z for p in hp) * 100))
        print("%-18s size %s cm, lowest %.1f, middle %.1f %.1f, slots %s, UV %s, %d hulls" % (n, [round(s, 1) for s in size], lo[2], (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, slots, uv.name, len(hulls)))
        if n == "SM_Yard_Ground":
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T * 100
            x, y = np.abs(v[:, 0]), np.abs(v[:, 1])
            inside = (x < 1790) & (y < 1290) & (x + y < 2590)
            top = v[inside][:, 2]
            print("    fighting ground: %d points, height %.2f to %.2f cm (cracks included)" % (inside.sum(), top.min(), top.max()))
            if top.max() > 2.0 or top.min() < -3.0:
                bad.append("the fighting ground is not flat enough")
    for b in bad:
        print("PROBLEM:", b)
    print("check_fbx: %s" % ("%d problems" % len(bad) if bad else "ok"))
    return bad


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    where = next((a for a in args if not a.startswith("-")), EXPORT)
    problems = check(where)
    if "--fbx" in args:
        problems += check_fbx(where)
    raise SystemExit(1 if problems else 0)
