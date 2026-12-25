"""Check one FBX file against the export rules, with nothing to compare it to.

The round-trip check needs the manifest that export_character.py writes.
This module needs only the FBX file, so it also works on files written by
another exporter (Auto-Rig Pro, the Blender for Unreal Engine add-on,
Blender's own File > Export). It can only check what a file shows by itself:
units, the Armature node, the root bone, scales, leaf bones, skin weights,
takes and keys. It cannot know what the source rig looked like.

It uses charpipe.fbx_reader and has no Blender dependency.
"""

from __future__ import annotations

import math
import os

from . import rules
from .fbx_reader import FbxScene

PASS, FAIL, INFO = "PASS", "FAIL", "info"


def inspect(path):
    """Return [(result, text)] for one file; result is PASS, FAIL or info."""
    lines = []

    def check(passed, text):
        lines.append((PASS if passed else FAIL, text))

    def info(text):
        lines.append((INFO, text))

    fbx = FbxScene.load(path)
    bones = fbx.bones()
    meshes = fbx.meshes()
    stacks = fbx.anim_stacks()
    fps = fbx.frame_rate
    info("written by: %s; FBX version %d; frame rate %g; %d bone(s), %d mesh(es), %d take(s)"
         % (fbx.creator or "unknown", fbx.version, fps, len(bones), len(meshes), len(stacks)))

    check(abs(fbx.unit_scale_factor - 1.0) < 1e-9,
          "File unit is the centimetre (one unit = %g cm)" % fbx.unit_scale_factor)

    worst, worst_name = 0.0, ""
    for model in fbx.models:
        deviation = max(abs(v - 1.0) for v in model.vector("Lcl Scaling", (1.0, 1.0, 1.0)))
        if deviation >= worst:
            worst, worst_name = deviation, model.name
    check(worst < 1e-5, "Every node has scale 1" + ("" if worst < 1e-5 else
                                                    " ('%s' has %g)" % (worst_name, worst + 1.0)))

    if not bones:
        check(False, "The file has a skeleton (no bones found)")
        return lines
    tops = [bone for bone in bones if fbx.parent_model(bone) is None or fbx.parent_model(bone).subtype != "LimbNode"]
    check(len(tops) == 1 and tops[0].name == rules.ROOT_BONE,
          "One top bone, named '%s' (found: %s)" % (rules.ROOT_BONE, ", ".join("'%s'" % b.name for b in tops)))
    above = sorted({fbx.parent_model(bone).name for bone in tops if fbx.parent_model(bone) is not None})
    grandparents = [fbx.parent_model(fbx.parent_model(bone)) for bone in tops if fbx.parent_model(bone) is not None]
    dropped = (not above) or (above == [rules.ARMATURE_NAME] and all(g is None for g in grandparents)
                              and fbx.creator.startswith("Blender"))
    check(dropped, "Nothing above the top bone except a top-level node named '%s' written by Blender (found: %s)"
          % (rules.ARMATURE_NAME, ", ".join("'%s'" % name for name in above) or "nothing"))
    root = fbx.model(rules.ROOT_BONE)
    if root is not None and meshes:      # an animation file stores the first frame's pose here instead
        position = root.vector("Lcl Translation", (0.0, 0.0, 0.0))
        check(math.sqrt(sum(v * v for v in position)) < 1e-4,
              "The root bone rests at the origin (found %g, %g, %g)" % position)
    leaves = [bone.name for bone in bones if bone.name.lower().endswith("_end")]
    check(not leaves, "No leaf bones (names ending in _end): %s" % (", ".join(leaves[:5]) or "none"))
    lowered = {}
    for bone in bones:
        lowered.setdefault(bone.name.lower(), []).append(bone.name)
    clashes = [" / ".join(names) for names in lowered.values() if len(names) > 1]
    check(not clashes, "No two bone names differ only in upper and lower case: %s" % ("; ".join(clashes[:3]) or "none"))

    check(not (meshes and fbx.of_kind("AnimationCurve")), "Mesh and animation are in separate files")
    for model, geom in meshes:
        vertices = fbx.geometry_vertices(geom)
        counts = [0] * len(vertices)
        for _bone, indices, weights in fbx.skin_clusters(geom):
            for index, weight in zip(indices, weights):
                if weight > rules.WEIGHT_EPSILON:
                    counts[index] += 1
        extents = [max(v[i] for v in vertices) - min(v[i] for v in vertices) for i in range(3)] if vertices else [0, 0, 0]
        info("mesh '%s': %d vertices, size in file units %.1f x %.1f x %.1f"
             % (model.name, len(vertices), extents[0], extents[1], extents[2]))
        tallest = max(extents) * fbx.unit_scale_factor
        check(rules.MIN_PLAUSIBLE_HEIGHT_CM <= tallest <= rules.MAX_PLAUSIBLE_HEIGHT_CM,
              "Mesh '%s' has a plausible size (largest side %.1f cm)" % (model.name, tallest))
        check(all(counts), "Mesh '%s': every vertex is weighted (%d are not)"
              % (model.name, sum(1 for c in counts if c == 0)))
        check(max(counts or [0]) <= rules.MAX_INFLUENCES,
              "Mesh '%s': at most %d bones on one vertex (most: %d)" % (model.name, rules.MAX_INFLUENCES, max(counts or [0])))

    if stacks:
        check(len(stacks) == 1, "One take (action) per file (found %d)" % len(stacks))
        name, start, stop, _stack = stacks[0]
        frames = (stop - start) * fps
        info("take '%s': %.4f s to %.4f s = %.2f frames at %g fps" % (name, start, stop, frames, fps))
        check(abs(start) < 1e-9, "The take starts at time 0 (starts at %.4f s)" % start)
        check(abs(frames - round(frames)) < 1e-3 and round(frames) >= 1, "The take is a whole number of frames long")
        if root is not None:
            curves = fbx.curves(root, "Lcl Translation")
            keys = sorted({len(times) for times, _values in curves.values()})
            check(keys == [int(round(frames)) + 1], "The root bone has one key per frame (%s keys for %d frames)"
                  % ("/".join(str(k) for k in keys) or "no", int(round(frames))))
            if len(curves) == 3:
                travel = math.sqrt(sum((curves[a][1][-1] - curves[a][1][0]) ** 2 for a in "XYZ"))
                info("root bone travel over the take: %.2f cm" % (travel * fbx.unit_scale_factor))
        worst = 0.0
        for bone in bones:
            for _axis, (_times, values) in fbx.curves(bone, "Lcl Scaling").items():
                if values:
                    worst = max(worst, max(abs(v - 1.0) for v in values))
        check(worst < 1e-5, "No bone is scaled at any key (largest deviation %g)" % worst)
    return lines


def format_lines(path, lines):
    out = [os.path.basename(path)]
    out += ["  %-4s  %s" % line for line in lines]
    failed = sum(1 for result, _text in lines if result == FAIL)
    out.append("  %d rule(s) checked, %d failed" % (sum(1 for r, _t in lines if r != INFO), failed))
    return "\n".join(out)


def passed(lines):
    return all(result != FAIL for result, _text in lines)
