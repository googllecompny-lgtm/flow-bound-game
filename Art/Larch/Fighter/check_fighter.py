"""Checks the exported fighter files against the asset contract. Reads the files, not the build's memory.

    PY Art/Larch/Fighter/check_fighter.py

- the manifest lists every clip of the contract's table, and every file it names exists;
- lengths are the contract's, rounded to whole frames at 30 per second; key times are the contract's;
- loops close: first and last frame within 0.1 degree and 0.1 cm for every bone;
- running: while a foot is down it moves backwards at 620 cm/s, in all eight directions;
- planted feet in other clips do not slide;
- at most 4 bones pull on a vertex; weights add up; both meshes and all clips have the same bones;
- the contract's bone names are all there; root stays at the origin;
- every material slot of the meshes has a material, every material's textures exist and have the size given.
"""

import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from fighterkit import clips as library, paths  # noqa: E402

sys.path.insert(0, paths.CHARACTERS)
from charpipe.fbx_reader import FbxScene  # noqa: E402

FPS = 30
CONTRACT = os.path.join(paths.REPO, "docs", "game", "ASSET-CONTRACT.md")
RUN_DIRECTIONS = {"RunF": 0, "RunFR": 45, "RunR": 90, "RunBR": 135, "RunB": 180, "RunBL": -135, "RunL": -90, "RunFL": -45}
SIDES = ("_l", "_r")
BONES = (["root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"]
         + [n + s for s in SIDES for n in ["clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball"]]
         + ["%s_%02d%s" % (f, k, s) for s in SIDES for f in ("thumb", "index", "middle", "ring", "pinky") for k in (1, 2, 3)])


def contract_clips():
    """{name: (length in seconds, loop, key time or None)} read from the table in the contract."""
    out = {}
    with open(CONTRACT, encoding="utf-8") as handle:
        text = handle.read()
    table = text[text.index("| Name | Length, loop | Key time | What |"):]
    for line in table.splitlines()[2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        names = re.findall(r"`(\w+)`", cells[0])
        lengths = [float(v) for v in re.findall(r"([\d.]+) s", cells[1])]
        key = re.findall(r"([\d.]+) s", cells[2])
        parts = cells[1].split(";")
        for i, name in enumerate(names):
            length = lengths[i] if len(lengths) == len(names) else lengths[0]
            loop = "loop" in (parts[i] if len(parts) == len(names) else cells[1])
            out[name] = (length, loop, float(key[0]) if key else None)
    return out


def png_size(path):
    with open(path, "rb") as handle:
        head = handle.read(26)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def load_clip(path):
    """World matrices (frames, bones, 4, 4) in centimetres and the bone names, through Blender's own importer."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False)
    armature = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    action = armature.animation_data.action
    start, end = (int(round(v)) for v in action.frame_range)
    names = [b.name for b in armature.pose.bones]
    out = np.zeros((end - start + 1, len(names), 4, 4))
    for f in range(start, end + 1):
        bpy.context.scene.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = armature.evaluated_get(graph)
        world = np.array(evaluated.matrix_world)
        for i, bone in enumerate(evaluated.pose.bones):
            m = world @ np.array(bone.matrix)
            m[:3, :3] /= np.linalg.norm(m[:3, :3], axis=0)
            m[:3, 3] *= 100.0
            out[f - start, i] = m
    return names, out


def angle(a, b):
    r = a.T @ b
    return np.degrees(np.arccos(np.clip((np.trace(r) - 1) / 2, -1, 1))) if np.trace(r) < 2.9999999 else 0.0


def run(log=print):
    failures = []
    count = [0]

    def check(name, passed, found=""):
        count[0] += 1
        if not passed:
            failures.append(name)
            log("FAIL  %s: %s" % (name, found))
        return passed

    with open(os.path.join(paths.EXPORT, "manifest.json"), encoding="utf-8") as handle:
        manifest = json.load(handle)
    wanted = contract_clips()
    listed = {a["name"]: a for a in manifest["animations"]}
    check("clip list", {"A_Fighter_" + n for n in wanted} == set(listed),
          "missing %s, extra %s" % (sorted({"A_Fighter_" + n for n in wanted} - set(listed)), sorted(set(listed) - {"A_Fighter_" + n for n in wanted})))
    worst_loop, worst_slide, speeds, longest = (0.0, 0.0, ""), (0.0, ""), {}, 0.0
    library_clips = {c.name: c for c in library.all_clips()}
    reference = None
    for name, (length, loop, key) in wanted.items():
        entry = listed.get("A_Fighter_" + name)
        if entry is None:
            continue
        path = os.path.join(paths.EXPORT, entry["file"])
        if not check("%s exists" % name, os.path.exists(path)):
            continue
        check("%s loop flag" % name, entry["loop"] == loop, entry["loop"])
        check("%s length" % name, abs(entry["length_s"] - length) <= 0.5 / FPS + 1e-3, "%s instead of %s" % (entry["length_s"], length))
        longest = max(longest, abs(entry["length_s"] - length))
        if key is not None:
            check("%s key time" % name, abs(entry.get("key_time_s", -1) - key) < 1e-6, entry.get("key_time_s"))
        names, motion = load_clip(path)
        reference = reference or names
        check("%s bones" % name, names == reference, "differ")
        check("%s frames in the file" % name, len(motion) == int(round(entry["length_s"] * FPS)) + 1, len(motion))
        index = {n: i for i, n in enumerate(names)}
        root = motion[:, index["root"], :3, 3]
        check("%s root stays at the origin" % name, np.abs(root).max() < 0.01, np.abs(root).max())
        if loop:
            move = np.linalg.norm(motion[0, :, :3, 3] - motion[-1, :, :3, 3], axis=1).max()
            turn = max(angle(motion[0, i, :3, :3], motion[-1, i, :3, :3]) for i in range(len(names)))
            check("%s closes" % name, move < 0.1 and turn < 0.1, "%.3f cm, %.3f degrees" % (move, turn))
            if max(move, turn) > max(worst_loop[:2]):
                worst_loop = (move, turn, name)
        contacts = library_clips[name].contacts
        if name in RUN_DIRECTIONS:
            a = np.radians(RUN_DIRECTIONS[name])
            ahead = np.array([-np.sin(a), -np.cos(a)])                # Blender axes: forward is -y, right is -x
            found = []
            for side, start, end in contacts:
                ball = motion[:, index["ball_" + side], :3, 3]
                for f in range(start, end):
                    v = (ball[f + 1, :2] - ball[f, :2]) * FPS
                    found.append((v @ -ahead, np.linalg.norm(v + ahead * 620.0)))
                level = ball[start:end + 1, 2]
                check("%s %s foot on the ground" % (name, side), np.ptp(level) < 0.5, "height changes by %.2f cm" % np.ptp(level))
            found = np.array(found)
            speeds[name] = (found[:, 0].min(), found[:, 0].max(), found[:, 1].max())
            check("%s stance speed" % name, found[:, 1].max() < 6.2, "%.1f to %.1f cm/s" % (found[:, 0].min(), found[:, 0].max()))
        else:
            for side, start, end in contacts:
                ball = motion[start:end + 1, index["ball_" + side], :3, 3]
                slide = np.linalg.norm(ball[:, :2] - ball[0, :2], axis=1).max()
                check("%s %s foot does not slide" % (name, side), slide < 0.5, "%.2f cm" % slide)
                if slide > worst_slide[0]:
                    worst_slide = (slide, "%s %s" % (name, side))
    slots = {m["name"] for m in manifest["materials"]}
    for entry in manifest["skeletal_meshes"]:
        name = entry["name"]
        scene = FbxScene.load(os.path.join(paths.EXPORT, entry["file"]))
        bones = [b.name for b in scene.bones()]
        check("%s contract bones" % name, set(BONES) <= set(bones), sorted(set(BONES) - set(bones)))
        check("%s same bones as the clips" % name, reference is None or sorted(bones) == sorted(reference), "differ")
        check("%s bone count" % name, entry["bones"] == len(bones), "%s, %s" % (entry["bones"], len(bones)))
        geometry = scene.meshes()[0]
        total = {}
        influence = {}
        clusters = scene.skin_clusters(geometry[1] if isinstance(geometry, tuple) else geometry)
        for _bone, indices, weights in clusters:
            for i, w in zip(indices, weights):
                if w > 1e-6:
                    influence[i] = influence.get(i, 0) + 1
                    total[i] = total.get(i, 0.0) + w
        check("%s influences" % name, max(influence.values()) <= 4, max(influence.values()))
        check("%s weights add up" % name, max(abs(t - 1) for t in total.values()) < 1e-3, max(abs(t - 1) for t in total.values()))
        materials = [m.name for m in scene.of_kind("Material")]
        check("%s slots" % name, set(materials) == set(entry["slots"]) and set(materials) <= slots, materials)
        check("%s height" % name, 180 < entry["height_cm"] < 188, entry["height_cm"])
        check("%s triangles" % name, 60000 <= entry["triangles"] <= 160000, entry["triangles"])
        check("%s side colour slot" % name, any(s.endswith("_Side") for s in entry["slots"]))
    textures = {t["name"]: t for t in manifest["textures"]}
    for material in manifest["materials"]:
        for role, texture in material["textures"].items():
            check("%s %s" % (material["name"], role), texture in textures, texture)
    for texture in textures.values():
        path = os.path.join(paths.EXPORT, texture["file"])
        if check("%s exists" % texture["name"], os.path.exists(path)):
            check("%s size" % texture["name"], png_size(path) == (texture["size"], texture["size"]), png_size(path))
    log("lengths: largest difference from the contract %.4f s (whole frames at 30 per second)" % longest)
    log("loops: worst closure %.4f cm, %.4f degrees (%s)" % worst_loop)
    for name, (low, high, error) in speeds.items():
        log("stance foot %-6s %.1f to %.1f cm/s, worst error in speed and direction %.2f cm/s" % (name, low, high, error))
    log("planted feet: worst slide %.3f cm (%s)" % worst_slide)
    log("check_fighter: %d checks, %d failed" % (count[0], len(failures)))
    return len(failures)


if __name__ == "__main__":
    result = run()
    sys.stdout.flush()
    os._exit(1 if result else 0)
