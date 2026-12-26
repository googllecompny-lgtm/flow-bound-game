"""Builds the Larch fighter: one body, two outfits, one skeleton, all clips, all textures.

    PY Art/Larch/Fighter/build_fighter.py -- [options]

PY is a Python with Blender's bpy module, or `blender --background --python`. Without options everything
except the previews is made. Options can be combined:

    --fetch       get the CC0 MakeHuman data (skipped when it is there)
    --body        shapes, texture layout, skin weights; Meshes/SK_Fighter_A.fbx and _B.fbx
    --anims       the 42 clips; Anims/A_Fighter_*.fbx
    --textures    Textures/T_Fighter*.png (needs --body once before)
    --previews    pictures in docs/art/previews/larch/ (needs all of the above; slow)
    --all         everything, previews too
    --check       the round trip of every FBX file and check_fighter.py
    --size N      size of the large textures (default 4096)
    --only A|B    work on one outfit
    --clips X Y   only these clips (for trying things out; the manifest keeps the full list)
    --pictures X  only these previews: a b face poses strips
"""

import argparse
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402,F401  (first, so that mathutils can be found)
import numpy as np  # noqa: E402

import fetch_makehuman  # noqa: E402
from fighterkit import character, fbx, figure, manifest, motion, paths, rig as rigging, studio  # noqa: E402


def cache(name):
    return os.path.join(paths.ensure(os.path.join(paths.SOURCE, "cache")), name)


def log(text):
    print(text, flush=True)


def peak_memory():
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576
    except ImportError:                 # Windows
        return 0.0


def sizes(size):
    return {"Cloth": size, "Gear": size, "Side": max(256, size // 2), "Skin": size, "Eye": min(1024, size), "Hair": min(1024, size)}


def step_body(fig, outfits):
    layout = character.build_layout(fig, log)
    with open(cache("layout.pkl"), "wb") as handle:
        pickle.dump(layout, handle)
    for which in outfits:
        person = character.Character(fig, which, layout, log)
        person.shade()
        keep = person.fig, person.clothes
        person.fig = person.clothes = None
        with open(cache("character_%s.pkl" % which), "wb") as handle:
            pickle.dump(person, handle)
        person.fig, person.clothes = keep
        scene = studio.reset()
        armature = rigging.make_armature(fig.rig)
        obj, mesh = person.blender_object(armature)
        record = fbx.export_mesh(scene, armature, obj, log)
        order = [character.slot_name(which, k) for k in person.mesh()[1]]
        manifest.remember(meshes={obj.name: {"name": obj.name, "slots": order, "bones": record["deform_bone_count"],
                                             "triangles": record["mesh"]["triangles"], "height_cm": record["mesh"]["height_cm"]}})
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(paths.ensure(paths.SOURCE), obj.name + ".blend"), check_existing=False)


def load_person(fig, which):
    path = cache("character_%s.pkl" % which)
    if not os.path.exists(path):
        raise SystemExit("Run --body first: %s is missing." % path)
    with open(path, "rb") as handle:
        person = pickle.load(handle)
    person.fig = fig
    return person


def step_anims(fig, only):
    clips = motion.sample(fig.rig, True, only, log)
    poses = {clip.name: p for clip, p in clips}
    fbx.export_animations(fig.rig, [c for c, _p in clips], lambda c: poses[c.name], log)
    np.savez_compressed(cache("poses.npz"), **poses)
    for clip, _p in clips:
        for problem in sorted(set(clip.problems))[:3]:
            log("  note: %s" % problem)
    if not only:
        manifest.remember(clips=[{"name": c.name, "loop": c.loop, "length_s": round(c.duration, 4), "frames": c.frames + 1,
                                  "key_time_s": c.key, "about": c.about} for c, _p in clips])


def step_textures(fig, outfits, size):
    with open(cache("layout.pkl"), "rb") as handle:
        layout = pickle.load(handle)
    studio.reset()
    made = character.paint_shared(fig, layout, sizes(size), log)
    for which in outfits:
        made.update(load_person(fig, which).paint(sizes(size), log))
    manifest.remember(textures=made)


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    parser = argparse.ArgumentParser(prog="build_fighter.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("fetch", "body", "anims", "textures", "previews", "all", "check"):
        parser.add_argument("--" + name, action="store_true")
    parser.add_argument("--size", type=int, default=4096)
    parser.add_argument("--only", choices=["A", "B"])
    parser.add_argument("--clips", nargs="+")
    parser.add_argument("--pictures", nargs="+", choices=["a", "b", "face", "poses", "strips"])
    options = parser.parse_args(arguments)
    steps = ["fetch", "body", "anims", "textures", "previews", "check"]
    chosen = [s for s in steps if getattr(options, s)]
    if options.all:
        chosen = steps
    elif not chosen:
        chosen = ["fetch", "body", "anims", "textures", "check"]
    outfits = [options.only] if options.only else ["A", "B"]
    started = time.time()
    fetch_makehuman.fetch()
    fig = figure.Figure()

    def timed(name, work):
        begin = time.time()
        log("== %s" % name)
        work()
        log("== %s done in %.0f s, most memory so far %.1f GB" % (name, time.time() - begin, peak_memory()))

    if "body" in chosen:
        timed("body and outfits", lambda: step_body(fig, outfits))
    if "anims" in chosen:
        timed("animations", lambda: step_anims(fig, options.clips))
    if "textures" in chosen:
        timed("textures", lambda: step_textures(fig, outfits, options.size))
    if {"body", "anims", "textures"} & set(chosen):
        manifest.write(log)
    if "previews" in chosen:
        from fighterkit import previews
        timed("previews", lambda: previews.make(fig, load_person, log, options.pictures))
    code = 0
    if "check" in chosen:
        total, failed = fbx.check(log=log)
        for row in failed[:20]:
            log("FAIL %s: %s: expected %s, found %s" % (row.file, row.check, row.expected, row.found))
        log("round trip: %d checks, %d failed" % (total, len(failed)))
        import check_fighter
        code = 1 if failed or check_fighter.run(log) else 0
    log("finished in %.1f minutes" % ((time.time() - started) / 60))
    sys.stdout.flush()
    os._exit(code)          # Blender's module can hang on exit when many scenes were made and removed


if __name__ == "__main__":
    main()
