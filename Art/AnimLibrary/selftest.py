"""Self-test of the survey scripts, on a character whose contents are known.

What it does: builds the synthetic fixture (make_selftest_fixture.py) in a
temporary folder, runs the inventory (inventory_library.py) on its zip
archive exactly as it would run on a downloaded pack, and compares what the
inventory reports with what the fixture is known to contain: bone count, root
bone at the origin, height, hierarchy depth, triangle count, clip lengths,
frame rate, which clip has root motion, which clip travels on the hips only,
the warning for an FBX file whose top node carries a scale of 100, and
that an archive the asset tools have already unpacked is not read twice.

It writes nothing into the repository and needs no library file.

How to run (either form), from any folder; takes a few seconds:
    blender --background --python selftest.py
    <python with bpy> selftest.py
Add `-- --keep DIR` to keep the generated files and CSVs in DIR.
Exit code 0 when every check passes, 1 otherwise.
"""

import argparse
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animlib_common as common  # noqa: E402
import inventory_library as inventory  # noqa: E402
import make_selftest_fixture as fixture  # noqa: E402


def _close(a, b, tolerance=0.01):
    return abs(float(a) - float(b)) <= tolerance


def run(work_dir):
    truth = fixture.truth()
    paths = fixture.build(os.path.join(work_dir, "fixture"))
    pack_in = os.path.join(work_dir, "downloaded")
    os.makedirs(pack_in, exist_ok=True)
    shutil.copy(paths["zip"], pack_in)
    out_dir = os.path.join(work_dir, "inventory")
    os.makedirs(out_dir, exist_ok=True)
    tables = inventory.run([pack_in], out_dir, quiet=True)

    def rows(name, header):
        return [row if isinstance(row, dict) else dict(zip(header, row)) for row in tables[name]]

    files = rows("files", inventory.FILES_HEADER)
    skeletons = rows("skeletons", inventory.SKELETONS_HEADER)
    clips = rows("clips", inventory.CLIPS_HEADER)
    meshes = rows("meshes", inventory.MESHES_HEADER)
    results = []

    def check(name, passed, detail):
        results.append((name, bool(passed), detail))

    check("three files found inside the archive (1 GLB, 2 FBX)",
          sorted(str(f["format"]) for f in files) == ["fbx", "fbx", "glb"],
          ", ".join(sorted(str(f["format"]) for f in files)))
    check("every file has one skeleton with %d bones" % truth["bone_count"],
          len(skeletons) == 3 and all(int(s["bone_count"]) == truth["bone_count"] for s in skeletons),
          ", ".join(str(s["bone_count"]) for s in skeletons))
    check("one root bone named 'root', at the origin",
          all(s["root_bones"] == truth["root_bone"] and s["root_at_origin"] in (True, "yes") for s in skeletons),
          ", ".join("%s/%s" % (s["root_bones"], s["root_at_origin"]) for s in skeletons))
    check("height %.2f m, which is %d Unreal units" % (truth["height_m"], round(truth["height_m"] * 100)),
          all(_close(s["rest_height_m"], truth["height_m"]) for s in skeletons),
          ", ".join(str(s["rest_height_m"]) for s in skeletons))
    check("deepest bone chain is %d levels below the root" % truth["max_depth"],
          all(int(s["max_depth"]) == truth["max_depth"] for s in skeletons),
          ", ".join(str(s["max_depth"]) for s in skeletons))
    check("character faces %s in Blender" % truth["facing"],
          all(s["facing_in_blender"] == truth["facing"] for s in skeletons),
          ", ".join(str(s["facing_in_blender"]) for s in skeletons))
    check("mesh has %d triangles" % truth["triangles"],
          len(meshes) == 3 and all(int(m["triangles"]) == truth["triangles"] for m in meshes),
          ", ".join(str(m["triangles"]) for m in meshes))
    names = sorted(set(str(c["clip"]) for c in clips))
    check("the %d clip names are found in every file" % len(truth["clips"]),
          names == sorted(truth["clips"]) and len(clips) == 3 * len(truth["clips"]),
          "%d rows: %s" % (len(clips), ", ".join(names)))
    wrong = [c["clip"] for c in clips if int(c["frames"]) != truth["clips"][c["clip"]]]  # keys on frames 1..N
    check("clip lengths in frames are right", not wrong, "wrong: %s" % (", ".join(wrong) or "none"))
    check("frame rate reported as %d for every clip" % truth["fps"],
          all(_close(c["file_fps"], truth["fps"]) for c in clips),
          ", ".join(sorted(set(str(c["file_fps"]) for c in clips))))
    for clip_name, distance in truth["root_motion_clips"].items():
        mine = [c for c in clips if c["clip"] == clip_name]
        check("%s is reported as root motion of %.1f m" % (clip_name, distance),
              mine and all(c["travel"] == inventory.TRAVEL_ROOT and _close(c["root_path_m"], distance, 0.05)
                           for c in mine),
              ", ".join("%s (%s m)" % (c["travel"], c["root_path_m"]) for c in mine))
    for clip_name, distance in truth["hips_only_clips"].items():
        mine = [c for c in clips if c["clip"] == clip_name]
        check("%s is reported as travelling %.1f m on the hips with a still root" % (clip_name, distance),
              mine and all(c["travel"] == inventory.TRAVEL_HIPS and _close(c["hips_max_horizontal_m"], distance, 0.05)
                           for c in mine),
              ", ".join("%s (%s m)" % (c["travel"], c["hips_max_horizontal_m"]) for c in mine))
    others = [c for c in clips if c["clip"] not in truth["root_motion_clips"]
              and c["clip"] not in truth["hips_only_clips"]]
    check("all other clips are reported as in place",
          all(c["travel"] == inventory.TRAVEL_IN_PLACE for c in others),
          ", ".join(sorted(set(str(c["travel"]) for c in others))))
    warned = [s for s in skeletons if "scale 100" in str(s["warnings"])]
    check("exactly the FBX with a scale-100 top node gets the scale warning",
          len(warned) == 1 and "DefaultScale" in str(warned[0]["file"]),
          ", ".join(os.path.basename(str(s["file"])) for s in warned) or "no file warned")

    # The asset tools unpack <name>.zip into a folder <name> beside it. The
    # inventory must read that folder and not unpack the archive a second time.
    layout = os.path.join(work_dir, "tools_layout")
    os.makedirs(layout, exist_ok=True)
    shutil.copy(paths["zip"], os.path.join(layout, "pack.zip"))
    common.safe_unzip(os.path.join(layout, "pack.zip"), os.path.join(layout, "pack"))
    assets, _notes = common.collect_assets([layout])
    check("an archive already unpacked by the asset tools is read once, not twice",
          len(assets) == 3 and not os.path.exists(os.path.join(layout, "pack_unpacked"))
          and all(a["archive"].endswith("pack.zip") for a in assets),
          "%d files, second copy made: %s" % (len(assets), os.path.exists(os.path.join(layout, "pack_unpacked"))))
    return results


def main():
    parser = argparse.ArgumentParser(description="Self-test of the animation-library survey scripts.")
    parser.add_argument("--keep", default=None, help="keep the generated files in this folder")
    args = parser.parse_args(common.script_args())
    work_dir = os.path.abspath(args.keep) if args.keep else tempfile.mkdtemp(prefix="animlib_selftest_")
    if common.is_inside(work_dir, common.REPO_ROOT):
        parser.error("--keep must be a folder outside the repository")
    try:
        results = run(work_dir)
    finally:
        if not args.keep:
            shutil.rmtree(work_dir, ignore_errors=True)
    failed = 0
    print("")
    for name, passed, detail in results:
        print("%s  %s  [%s]" % ("PASS" if passed else "FAIL", name, detail))
        failed += 0 if passed else 1
    print("\nself-test: %d of %d checks passed" % (len(results) - failed, len(results)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
