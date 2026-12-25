"""Build the placeholder mannequin, its test skeleton and its three test clips.

Makes:  Art/Source/Characters/SK_TestMannequin.blend
        (mesh SK_TestMannequin, armature object "Armature", actions
        A_TestMannequin_RootMotion300, A_TestMannequin_LimbSweep and
        A_TestMannequin_ReadyIdle)

Everything in that file is a pipeline test asset, not game content.

Run with the bpy module:
    python Art/Characters/build_test_mannequin.py
or with a normal Blender:
    blender --background --python Art/Characters/build_test_mannequin.py

Optional arguments (after a "--" marker):
    --out FILE.blend    write somewhere else
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from charpipe import cli, mannequin  # noqa: E402


def build(out_path=None):
    """Build the scene and save it. Returns a small summary dictionary."""
    if out_path is None:
        out_path = os.path.join(cli.default_paths()["source"], mannequin.BLEND_NAME)
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    scene, arm_obj, mesh_obj, clips = mannequin.build_scene()

    mesh = mesh_obj.data
    mesh.calc_loop_triangles()
    zs = [v.co.z for v in mesh.vertices]
    summary = {
        "file": out_path,
        "triangles": len(mesh.loop_triangles),
        "vertices": len(mesh.vertices),
        "height_m": max(zs) - min(zs),
        "lowest_z_m": min(zs),
        "bones": len(arm_obj.data.bones),
        "materials": [m.name for m in mesh.materials],
        "clips": [(a.name, int(a.frame_start), int(a.frame_end)) for a in clips],
        "fps": scene.render.fps,
    }

    # No ".blend1" backup copies next to the generated file.
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=out_path, check_existing=False, compress=True)
    return summary


def main():
    parser = argparse.ArgumentParser(prog="build_test_mannequin.py", description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=None, help="path of the .blend file to write")
    args = parser.parse_args(cli.script_args())
    summary = build(args.out)
    print("Built %s" % cli.display_path(summary["file"]))
    print("  mesh: %d triangles, %d vertices, height %.4f m, lowest point z = %.4f m"
          % (summary["triangles"], summary["vertices"], summary["height_m"], summary["lowest_z_m"]))
    print("  skeleton: %d bones, all deform" % summary["bones"])
    print("  materials: %s" % ", ".join(summary["materials"]))
    print("  frame rate: %d" % summary["fps"])
    for name, start, end in summary["clips"]:
        print("  clip: %s, frames %d to %d" % (name, start, end))


if __name__ == "__main__":
    main()
