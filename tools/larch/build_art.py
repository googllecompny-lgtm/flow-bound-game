#!/usr/bin/env python3
"""Makes all the art of the game Larch: sounds, effects kit, world, fighters. Works on Windows, Linux and macOS.

    python tools/larch/build_art.py                     everything that is missing or whose scripts have changed
    python tools/larch/build_art.py --only world        some of: sounds, effects, world, fighter
    python tools/larch/build_art.py --force             everything again

Run it with a Python that has Blender's module "bpy" (pip install bpy==5.2.6; Python 3.13), numpy and Pillow.
On Windows tools\\larch\\larch.ps1 art sets that up and calls this. The results go to Art/Export, which Git does
not hold. The fighter needs MakeHuman's free (CC0) body, which its script downloads from GitHub: git must be there.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXPORT = os.path.join(ROOT, "Art", "Export")
STAMPS = os.path.join(EXPORT, "Larch", "built.json")

# Name: folders whose scripts make it, the commands, and a file that is there when it has been made.
STEPS = {
    "sounds": (["Art/Larch/Sound"], [["Art/Larch/Sound/make_sounds.py"], ["Art/Larch/Sound/make_music.py"]], "Larch/Sound/S_Land.wav"),
    "effects": (["Art/VFX"], [["Art/VFX/make_textures.py"], ["Art/VFX/make_meshes.py"]], "VFX/SM_VFX_Ring.fbx"),
    "world": (["Art/Larch/World"], [["Art/Larch/World/build_world.py", "--textures", "--meshes"], ["Art/Larch/World/check_world.py"]], "Larch/World/yard.json"),
    "fighter": (["Art/Larch/Fighter", "Art/Characters/charpipe"], [["Art/Larch/Fighter/build_fighter.py"]], "Larch/Fighter/manifest.json"),
}


def fingerprint(folders):
    """Changes when any script of the folders does."""
    digest = hashlib.sha1()
    for folder in folders:
        for place, below, names in os.walk(os.path.join(ROOT, *folder.split("/"))):
            below[:] = sorted(name for name in below if not name.startswith("__"))
            for name in sorted(names):
                if name.endswith((".py", ".csv", ".json")):
                    with open(os.path.join(place, name), "rb") as handle:
                        digest.update(name.encode() + handle.read().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Make all the art of the game Larch.")
    parser.add_argument("--only", help="some of: %s" % ", ".join(STEPS))
    parser.add_argument("--force", action="store_true", help="also what is there and up to date")
    args = parser.parse_args()
    chosen = args.only.split(",") if args.only else list(STEPS)
    unknown = [name for name in chosen if name not in STEPS]
    if unknown:
        sys.exit("build_art: unknown: %s. There are: %s" % (", ".join(unknown), ", ".join(STEPS)))
    try:
        import bpy  # noqa: F401
    except ImportError:
        sys.exit("build_art: this Python has no Blender module. See the head of this file.")

    os.makedirs(os.path.dirname(STAMPS), exist_ok=True)
    stamps = {}
    if os.path.exists(STAMPS):
        with open(STAMPS, encoding="utf-8") as handle:
            stamps = json.load(handle)
    environment = dict(os.environ, PYTHONHASHSEED="0", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for name in chosen:
        folders, commands, proof = STEPS[name]
        mark = fingerprint(folders)
        if not args.force and stamps.get(name) == mark and os.path.exists(os.path.join(EXPORT, *proof.split("/"))):
            print("build_art: %s is up to date" % name)
            continue
        began = time.time()
        log = os.path.join(EXPORT, "Larch", name + ".log")
        with open(log, "w", encoding="utf-8") as handle:
            for command in commands:
                print("build_art: %s ..." % " ".join([os.path.basename(command[0])] + command[1:]), flush=True)
                code = subprocess.run([sys.executable, os.path.join(ROOT, *command[0].split("/")), *command[1:]], cwd=ROOT, env=environment, stdout=handle, stderr=subprocess.STDOUT).returncode
                handle.flush()
                if code:
                    with open(log, encoding="utf-8", errors="replace") as text:
                        print("".join(text.readlines()[-25:]))
                    sys.exit("build_art: %s ended with code %s. Everything it said: %s" % (command[0], code, log))
        # Read again first: another build_art for another part may have finished meanwhile.
        if os.path.exists(STAMPS):
            with open(STAMPS, encoding="utf-8") as handle:
                stamps = json.load(handle)
        stamps[name] = mark
        with open(STAMPS, "w", encoding="utf-8") as handle:
            json.dump(stamps, handle, indent=1)
        print("build_art: %s done in %d s" % (name, time.time() - began), flush=True)
    print("build_art: all there, in Art/Export")


if __name__ == "__main__":
    main()
