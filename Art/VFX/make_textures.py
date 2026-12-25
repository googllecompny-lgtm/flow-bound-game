"""Write the effects-kit textures as PNG files, plus a measurement report.

What it makes
    Art/Export/VFX/T_VFX_*.png      8-bit PNG files holding linear mask data
    Art/VFX/reports/textures.json   sizes, channel layout, seam measurements,
                                    flipbook loop measurements and file hashes

How to run it (from the repository root; needs Python 3 with numpy and Pillow)

    python3 Art/VFX/make_textures.py

Options
    --out DIR       where to write the PNG files (default: Art/Export/VFX)
    --report FILE   where to write the report   (default: Art/VFX/reports/textures.json)

The same command also works inside Blender's Python
(``blender --background --python Art/VFX/make_textures.py -- --out DIR``) as
long as that Python has Pillow; Blender is not needed for this script.

Import note for Unreal Engine: these files are masks, not colours. Switch sRGB
off on every one of them after import. See docs/art/vfx-kit.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import kit_textures as kt  # noqa: E402

DEFAULT_OUT = os.path.normpath(os.path.join(HERE, "..", "Export", "VFX"))
DEFAULT_REPORT = os.path.join(HERE, "reports", "textures.json")
COVERAGE_THRESHOLDS = (0.1, 0.25, 0.5, 0.75, 0.9)


def script_args(argv):
    """Arguments meant for this script: everything after a lone "--" if present."""
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    return argv[1:]


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel(path):
    """Path relative to the repository root, with forward slashes, for reports."""
    root = os.path.normpath(os.path.join(HERE, "..", ".."))
    return os.path.relpath(path, root).replace(os.sep, "/")


def round_dict(d, digits=4):
    return {k: (round(v, digits) if isinstance(v, float) else v) for k, v in d.items()}


def describe(tex, path):
    data = tex.data
    entry = {
        "name": tex.name,
        "file": rel(path),
        "width": int(data.shape[1]),
        "height": int(data.shape[0]),
        "mode": tex.mode,
        "bit_depth": 8,
        "data": "linear (import with sRGB off)",
        "purpose": tex.purpose,
        "tiles_u": tex.tiles_u,
        "tiles_v": tex.tiles_v,
        "histogram": tex.histogram,
        "notes": tex.notes,
        "bytes": os.path.getsize(path),
        "sha256": sha256_of(path),
    }
    if tex.channels:
        entry["channels"] = tex.channels
        entry["min_alpha"] = int(data[..., 3].min())
    if tex.mode == "L":
        entry["min"] = int(data.min())
        entry["max"] = int(data.max())
        entry["mean"] = round(float(data.mean()) / 255.0, 4)
        if tex.tiles_u or tex.tiles_v:
            seams = {}
            for axis, flag in (("u", tex.tiles_u), ("v", tex.tiles_v)):
                if flag:
                    rep = kt.seam_report(data, axis)
                    seams[axis] = round_dict(rep)
                    seams[axis]["clean"] = bool(kt.seam_is_clean(rep))
            entry["seam"] = seams
        if tex.histogram in ("equalised", "natural"):
            entry["coverage"] = {str(t): round(kt.coverage(data, t), 4) for t in COVERAGE_THRESHOLDS}
    return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the effects-kit textures.")
    parser.add_argument("--out", default=DEFAULT_OUT, help="folder for the PNG files")
    parser.add_argument("--report", default=DEFAULT_REPORT, help="path of the JSON report")
    args = parser.parse_args(script_args(sys.argv if argv is None else argv))

    os.makedirs(args.out, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)

    textures = kt.build_all()
    entries = []
    for name, tex in textures.items():
        path = os.path.join(args.out, name + ".png")
        Image.fromarray(tex.data, tex.mode).save(path, format="PNG", optimize=True)
        entries.append(describe(tex, path))
        print(f"wrote {rel(path)}  {tex.data.shape[1]}x{tex.data.shape[0]} {tex.mode}")

    # Flipbook loop measurements, taken from the sheet exactly as written.
    sheet = textures["T_VFX_PuffLoop_8x8_M"].data
    frames = np.stack([kt.flipbook_frame_from_sheet(sheet, i) for i in range(kt.FLIPBOOK_FRAMES)])
    loop = kt.loop_report(frames)
    extra = kt.to_u8(kt.puff_frame(kt.FLIPBOOK_FRAMES))  # the frame after the last one
    border = max(int(frames[:, 0, :].max()), int(frames[:, -1, :].max()),
                 int(frames[:, :, 0].max()), int(frames[:, :, -1].max()))
    flipbook = {
        "texture": "T_VFX_PuffLoop_8x8_M",
        "grid": [kt.FLIPBOOK_GRID, kt.FLIPBOOK_GRID],
        "frames": kt.FLIPBOOK_FRAMES,
        "frame_size": kt.FLIPBOOK_FRAME,
        "order": "left to right, then top to bottom; frame 0 is top-left",
        "frame_after_last_equals_frame_0": bool(np.array_equal(extra, frames[0])),
        "largest_border_value": border,
        "wrap_step": round(loop["wrap_step"], 4),
        "inner_step_mean": round(loop["inner_mean"], 4),
        "inner_step_min": round(loop["inner_min"], 4),
        "inner_step_max": round(loop["inner_max"], 4),
        "wrap_ratio": round(loop["wrap_ratio"], 4),
        "steps": [round(s, 4) for s in loop["steps"]],
    }

    report = {
        "generator": "Art/VFX/make_textures.py",
        "note": "8-bit PNG, linear data. Import into Unreal Engine with sRGB switched off.",
        "seam_fields": "step = mean absolute difference between neighbouring lines, in 8-bit levels; "
                       "kink = the same for the second difference. *_seam is measured across the "
                       "wrap-around edge, *_mean and *_max over all interior pairs.",
        "coverage_field": "fraction of pixels still shown by an erosion material at that threshold",
        "textures": entries,
        "flipbook": flipbook,
    }
    with open(args.report, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(f"wrote {rel(args.report)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
