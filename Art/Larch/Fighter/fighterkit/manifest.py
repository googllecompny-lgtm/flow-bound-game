"""manifest.json, exactly as docs/game/ASSET-CONTRACT.md describes it."""

import os

from . import paths
from .character import SLOTS, slot_name
from .fbx import read_json, write_json

STATE = os.path.join(paths.SOURCE, "state.json")


def remember(**items):
    """Steps can be run one at a time; what each of them made is kept here until the manifest is written."""
    state = read_json(STATE, {})
    for key, value in items.items():
        if isinstance(value, dict) and isinstance(state.get(key), dict):
            state[key].update(value)
        else:
            state[key] = value
    write_json(STATE, state)
    return state


def texture_name(which, slot):
    return {"Skin": "T_Fighter_Skin", "Eye": "T_Fighter_Eye", "Hair": "T_Fighter_Hair"}.get(slot, "T_Fighter%s_%s" % (which, slot))


def write(log=print):
    state = read_json(STATE, {})
    textures = []
    for name in sorted(state.get("textures", {})):
        kind = {"D": "color", "N": "normal", "ORM": "orm"}[name.rsplit("_", 1)[1]]
        textures.append({"name": name, "file": "Textures/%s.png" % name, "kind": kind, "size": state["textures"][name]})
    materials, seen = [], set()
    for which in "AB":
        for slot, master in SLOTS.items():
            name = slot_name(which, slot)
            if name in seen:
                continue
            seen.add(name)
            base = texture_name(which, slot)
            materials.append({"name": name, "master": master,
                              "textures": {"BaseColor": base + "_D", "Normal": base + "_N", "ORM": base + "_ORM"},
                              "scalars": {"Tiling": 1.0, "NormalStrength": 1.0, "RoughnessScale": 1.0},
                              "vectors": {"Tint": [1, 1, 1, 1]}})
    meshes = [{"name": m["name"], "file": "Meshes/%s.fbx" % m["name"], "slots": m["slots"], "bones": m["bones"],
               "triangles": m["triangles"], "height_cm": m["height_cm"]} for m in state.get("meshes", {}).values()]
    animations = []
    for c in state.get("clips", []):
        entry = {"name": "A_Fighter_" + c["name"], "file": "Anims/A_Fighter_%s.fbx" % c["name"], "loop": c["loop"],
                 "length_s": c["length_s"], "frames": c["frames"]}
        if c.get("key_time_s") is not None:
            entry["key_time_s"] = c["key_time_s"]
        animations.append(entry)
    data = {"textures": textures, "materials": materials, "static_meshes": [], "skeletal_meshes": meshes, "animations": animations}
    write_json(os.path.join(paths.EXPORT, "manifest.json"), data)
    log("manifest.json: %d textures, %d materials, %d skeletal meshes, %d animations"
        % (len(textures), len(materials), len(meshes), len(animations)))
    return data
