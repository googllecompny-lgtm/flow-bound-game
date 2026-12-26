"""One command for the World track: textures, meshes, manifest.json, yard.json, checks, pictures.

    python Art/Larch/World/build_world.py -- --all                 everything
    python Art/Larch/World/build_world.py -- --textures --meshes   what Unreal needs, without pictures
    blender --background --python Art/Larch/World/build_world.py -- --meshes

Options (after the "--")
    --textures          paint the textures
    --meshes            build and export the meshes, and write manifest.json and yard.json
    --previews [LIST]   photograph the result: hero,play,pieces,materials,props (all of them if no list is given), or hero4k
    --all               textures, meshes, check, previews (without hero4k)
    --size N            texture size for quick tests: 4096 is full size, 1024 a quarter of it
    --only LIST         only these textures (Clay,Stone) or meshes (SM_Barrel); the rest is kept from the last run
    --samples N         samples per pixel of the pictures
    --out FOLDER        write somewhere else than Art/Export/Larch/World
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EXPORT = os.path.join(REPO, "Art", "Export", "Larch", "World")


def script_args():
    a = sys.argv
    return a[a.index("--") + 1:] if "--" in a else a[1:]


def make_textures(out, size, only):
    """Two halves side by side, each in its own process, when this Python can start another one."""
    import textures
    folder = os.path.join(out, "Textures")
    names = [n for n in textures.SETS if not only or n in only]
    if not names:
        return
    python = sys.executable if "python" in os.path.basename(sys.executable).lower() else None
    if python and len(names) > 1:
        halves = [[n for n in names if n in ("Clay", "Stone", "Iron", "Canvas", "Coal")], []]
        halves[1] = [n for n in names if n not in halves[0]]
        runs = [subprocess.Popen([python, os.path.join(HERE, "textures.py"), "--", "--size", str(size), "--out", folder, "--only", ",".join(h)]) for h in halves if h]
        if any([r.wait() for r in runs]):
            raise SystemExit("painting the textures failed")
    else:
        textures.build(folder, size, names)


def texture_entries(out):
    import textures
    folder = os.path.join(out, "Textures")
    entries = []
    for name in textures.SETS:
        path = os.path.join(folder, name + ".json")
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                entries += json.load(f)
    return entries


def make_meshes(out, only):
    import bpy

    import catalogue
    import layout
    import meshkit as mk
    bpy.ops.wm.read_factory_settings(use_empty=True)
    listing = os.path.join(out, "Meshes", "meshes.json")
    known = {}
    if os.path.isfile(listing):
        with open(listing, encoding="utf-8") as f:
            known = {m["name"]: m for m in json.load(f)}
    order = catalogue.meshes()
    for name, fn in order.items():
        if only and name not in only:
            continue
        start = time.time()
        info, mesh = mk.export(fn(), name, os.path.join(out, "Meshes"))
        bpy.data.meshes.remove(mesh)
        if name == "SM_Yard_Ground":
            info["collision"] = "hulls"
        known[name] = info
        print("%-22s %8d triangles %2d hulls %6.2f MB  %s cm  %.1f s" % (name, info["triangles"], info["hulls"], info["mb"], info["size_cm"], time.time() - start), flush=True)
    listed = [known[n] for n in order if n in known]
    with open(listing, "w", encoding="utf-8") as f:
        json.dump(listed, f, indent=1)
    write_lists(out)
    with open(os.path.join(out, "yard.json"), "w", encoding="utf-8") as f:
        json.dump(layout.yard_json(), f, indent=1)


def write_lists(out):
    import catalogue
    listing = os.path.join(out, "Meshes", "meshes.json")
    meshes = []
    if os.path.isfile(listing):
        with open(listing, encoding="utf-8") as f:
            meshes = json.load(f)
    data = {"textures": texture_entries(out), "materials": catalogue.materials(), "static_meshes": meshes}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--textures", action="store_true")
    p.add_argument("--meshes", action="store_true")
    p.add_argument("--previews", nargs="?", const="hero,play,pieces,materials,props")
    p.add_argument("--all", action="store_true")
    p.add_argument("--size", type=int, default=4096)
    p.add_argument("--only", default="")
    p.add_argument("--samples", type=int, default=0)
    p.add_argument("--out", default=EXPORT)
    a = p.parse_args(script_args())
    only = [s for s in a.only.split(",") if s]
    if a.all:
        a.textures = a.meshes = True
        a.previews = a.previews or "hero,play,pieces,materials,props"
    start = time.time()
    if a.textures:
        make_textures(a.out, a.size, only)
        write_lists(a.out)
    if a.meshes:
        make_meshes(a.out, only)
    print("built in %.0f s" % (time.time() - start), flush=True)
    if a.textures or a.meshes:
        import check_world
        if check_world.check(a.out):
            raise SystemExit(1)
    if a.previews:
        import shots
        for name in a.previews.split(","):
            shots.SHOTS[name](a.out, a.samples)


if __name__ == "__main__":
    main()
