"""Draw labelled contact sheets of the effects-kit textures (no Blender needed).

What it makes (in docs/art/previews/vfx/)
    vfx_01_noise_textures.jpg    the five tiling noises, each repeated 2 x 2 so a
                                 seam would show, plus a full-size crop across
                                 the wrap-around corner
    vfx_02_shape_textures.jpg    shapes, erosion ramps and the UV debug texture
    vfx_03_packed_textures.jpg   the two channel-packed textures, split by channel
    vfx_04_flipbook.jpg          all 64 flipbook frames and the loop point
    vfx_05_erosion.jpg           what the erosion threshold and the vertex-colour
                                 fade do (the master-material maths done in numpy)

It reads the PNG files exactly as exported, so run make_textures.py first.

How to run it (from the repository root; needs Python 3 with numpy and Pillow)

    python3 Art/VFX/make_textures.py
    python3 Art/VFX/make_texture_previews.py

Options
    --textures DIR   folder holding the T_VFX_*.png files (default: Art/Export/VFX)
    --out DIR        folder for the preview images (default: docs/art/previews/vfx)

Also works inside Blender's Python:
``blender --background --python Art/VFX/make_texture_previews.py -- --out DIR``.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import kit_textures as kt  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_TEXTURES = os.path.join(ROOT, "Art", "Export", "VFX")
DEFAULT_OUT = os.path.join(ROOT, "docs", "art", "previews", "vfx")
REPORT = os.path.join(HERE, "reports", "textures.json")

SHEET_WIDTH = 1600
MAX_BYTES = 390_000
BACKGROUND = (30, 30, 32)
PANEL = (44, 44, 48)
TEXT = (232, 232, 232)
DIM = (160, 160, 165)
MARK = (255, 190, 60)   # amber: marks where a texture repeats (colour carries information)


def script_args(argv):
    if "--" in argv:
        return argv[argv.index("--") + 1:]
    return argv[1:]


def font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf") if bold
                 else ("DejaVuSans.ttf", "LiberationSans-Regular.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


F_TITLE = font(30, bold=True)
F_SUB = font(18)
F_LABEL = font(17, bold=True)
F_NOTE = font(14)
F_TINY = font(12)


def load(textures_dir, name):
    path = os.path.join(textures_dir, name + ".png")
    if not os.path.exists(path):
        raise SystemExit(f"missing {path}; run Art/VFX/make_textures.py first")
    return np.asarray(Image.open(path))


def grey_image(arr):
    return Image.fromarray(np.asarray(arr, dtype=np.uint8), "L").convert("RGB")


def tiled(arr, side):
    """The texture repeated 2 x 2 at full size, then scaled to ``side`` pixels."""
    rep = np.tile(arr, (2, 2) if arr.ndim == 2 else (2, 2, 1))
    img = Image.fromarray(rep, "L" if arr.ndim == 2 else "RGB").convert("RGB")
    return img.resize((side, side), Image.LANCZOS)


def wrap_lines(draw, text, fnt, width):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


class Sheet:
    """A dark page with a title, a subtitle and a grid of labelled pictures."""

    def __init__(self, title, subtitle, height):
        self.img = Image.new("RGB", (SHEET_WIDTH, height), BACKGROUND)
        self.draw = ImageDraw.Draw(self.img)
        self.draw.text((30, 20), title, font=F_TITLE, fill=TEXT)
        y = 62
        for line in wrap_lines(self.draw, subtitle, F_SUB, SHEET_WIDTH - 60):
            self.draw.text((30, y), line, font=F_SUB, fill=DIM)
            y += 24
        self.top = y + 14
        self.bottom = self.top      # lowest point drawn so far; the page is cut below it when saved
        self.footer_text = ""

    def cell(self, x, y, picture, label, notes=(), repeat_marks=False, note_width=None):
        """Paste ``picture`` at (x, y) with a label above and notes below."""
        w, h = picture.size
        self.draw.text((x, y), label, font=F_LABEL, fill=TEXT)
        py = y + 30
        self.draw.rectangle([x - 1, py - 1, x + w, py + h], outline=(90, 90, 95))
        self.img.paste(picture, (x, py))
        if repeat_marks:
            # Small amber ticks outside the picture where one copy ends and the next begins.
            mx, my = x + w // 2, py + h // 2
            self.draw.polygon([(mx - 6, py - 9), (mx + 6, py - 9), (mx, py - 2)], fill=MARK)
            self.draw.polygon([(mx - 6, py + h + 9), (mx + 6, py + h + 9), (mx, py + h + 2)], fill=MARK)
            self.draw.polygon([(x - 9, my - 6), (x - 9, my + 6), (x - 2, my)], fill=MARK)
            self.draw.polygon([(x + w + 9, my - 6), (x + w + 9, my + 6), (x + w + 2, my)], fill=MARK)
        ny = py + h + 12
        for note in notes:
            for line in wrap_lines(self.draw, note, F_NOTE, note_width or w):
                self.draw.text((x, ny), line, font=F_NOTE, fill=DIM)
                ny += 18
        self.bottom = max(self.bottom, ny)
        return ny

    def footer(self, text):
        self.footer_text = text

    def save(self, path):
        """Cut the page below the last thing drawn, add the footer and write a
        JPEG under the size limit, lowering quality only if needed."""
        height = min(self.img.height, self.bottom + 52)
        self.img = self.img.crop((0, 0, SHEET_WIDTH, height))
        ImageDraw.Draw(self.img).text((30, height - 30), self.footer_text, font=F_NOTE, fill=DIM)
        for quality in (88, 85, 82, 78, 74, 70, 66, 62, 58):
            buffer = io.BytesIO()
            self.img.save(buffer, format="JPEG", quality=quality, optimize=True, subsampling=1)
            if buffer.tell() <= MAX_BYTES:
                break
        with open(path, "wb") as handle:
            handle.write(buffer.getvalue())
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        print(f"wrote {rel}  {self.img.width}x{self.img.height}  {buffer.tell() // 1024} KB  (JPEG quality {quality})")
        return buffer.tell()


def seam_note(report, name):
    entry = next(t for t in report["textures"] if t["name"] == name)
    seam = entry.get("seam", {})
    parts = []
    for axis, word in (("u", "left-right"), ("v", "top-bottom")):
        if axis in seam:
            parts.append(f"{word} seam {seam[axis]['step_seam']:.2f}, inside {seam[axis]['step_mean']:.2f}")
    return "Change between neighbouring pixel lines, in grey levels: " + "; ".join(parts) + "."


# --------------------------------------------------------------------------
def sheet_noise(tex_dir, out_dir, report):
    side, gap, left = 490, 35, 30
    names = [("T_VFX_NoiseSoft_M", "large soft blobs; main erosion mask"),
             ("T_VFX_NoiseSharp_M", "fine grit; crisp, busy erosion edges"),
             ("T_VFX_NoiseCells_M", "cells; erosion opens round holes"),
             ("T_VFX_NoiseRidged_M", "thin bright veins; a detail layer"),
             ("T_VFX_NoiseStreak_M", "streaks along U; trails and speed lines")]
    sheet = Sheet("Effects kit: tiling noise textures",
                  "Each texture (512 px) is shown repeated 2 x 2. The amber ticks mark where one copy ends and the "
                  "next begins: no line or jump should be visible there. Greyscale masks, linear data, sRGB off in Unreal.",
                  1600)
    row_h = side + 30 + 12 + 3 * 18 + 26
    for i, (name, what) in enumerate(names):
        x = left + (i % 3) * (side + gap)
        y = sheet.top + (i // 3) * row_h
        sheet.cell(x, y, tiled(load(tex_dir, name), side), name,
                   [what[0].upper() + what[1:] + ".", seam_note(report, name)], repeat_marks=True)
    # Sixth cell: pixel-exact crop over the corner where four copies meet.
    sharp = load(tex_dir, "T_VFX_NoiseSharp_M")
    rep = np.tile(sharp, (2, 2))
    c = sharp.shape[0]
    crop = rep[c - side // 2:c + side // 2, c - side // 2:c + side // 2]
    x = left + 2 * (side + gap)
    y = sheet.top + row_h
    sheet.cell(x, y, grey_image(crop), "Full-size crop where four copies meet",
               ["T_VFX_NoiseSharp_M at 100 %, not scaled. The meeting point of the four copies is exactly "
                "in the middle of this picture (see the ticks)."], repeat_marks=True)
    sheet.footer("Made by Art/VFX/make_texture_previews.py from the exported PNG files. Seam figures: Art/VFX/reports/textures.json.")
    return sheet.save(os.path.join(out_dir, "vfx_01_noise_textures.jpg"))


def sheet_shapes(tex_dir, out_dir):
    side, gap, left = 490, 35, 30
    items = [("T_VFX_ShapeRadial_M", ["Soft round falloff for flashes and glows on flat cards.",
                                      "Black at the border on every side."]),
             ("T_VFX_ShapeRing_M", ["Ring with a crisp outer edge and a soft inner tail: a shockwave profile.",
                                    "Black at the border on every side."]),
             ("T_VFX_ShapeBand_M", ["Soft band across V. Softens the two long edges of a strip.",
                                    "Constant along U, so it may pan or repeat along U."]),
             ("T_VFX_GradLinear_M", ["Straight ramp, 0 at U = 0 to 1 at U = 1: dissolves a mesh from one end.",
                                     "A ramp: the jump at the left-right repeat is intended. Clamp U."]),
             ("T_VFX_GradCurved_M", ["Ramp with a bowed front: the centre line leads, the edges lag.",
                                     "A ramp: the jump at the repeat is intended. Clamp U and V."]),
             ("T_VFX_DebugFlow_M", ["Working aid for checking UVs: arrows point to U = 1 and brighten along U.",
                                    "White bar: U = 0. Solid line: V = 0. Dashed line: V = 1."])]
    sheet = Sheet("Effects kit: shapes, erosion ramps and the UV debug texture",
                  "Each texture (256 px) is shown repeated 2 x 2; amber ticks mark the repeat. Shapes are black at their "
                  "border, so they sit cleanly on a card. Ramps are meant to be used once across a mesh, not repeated.",
                  1600)
    row_h = side + 30 + 12 + 3 * 18 + 26
    for i, (name, notes) in enumerate(items):
        x = left + (i % 3) * (side + gap)
        y = sheet.top + (i // 3) * row_h
        sheet.cell(x, y, tiled(load(tex_dir, name), side), name, notes, repeat_marks=True)
    sheet.footer("Made by Art/VFX/make_texture_previews.py from the exported PNG files.")
    return sheet.save(os.path.join(out_dir, "vfx_02_shape_textures.jpg"))


def sheet_packed(tex_dir, out_dir, report):
    side, gap, left = 284, 30, 30
    sheet = Sheet("Effects kit: channel-packed textures",
                  "One file holds four different masks, one in each of the red, green, blue and alpha channels. A material "
                  "then reads four masks with a single texture sample. Left: the file as a picture viewer shows it. "
                  "Right: the four channels separately.",
                  1200)
    y = sheet.top
    for name, do_tile in (("T_VFX_NoisePack_M", True), ("T_VFX_ShapePack_M", False)):
        arr = load(tex_dir, name)
        entry = next(t for t in report["textures"] if t["name"] == name)
        rgb = arr[..., :3]
        if do_tile:
            combined = tiled(rgb, side)
        else:
            combined = Image.fromarray(rgb, "RGB").resize((side, side), Image.LANCZOS)
        sheet.cell(left, y, combined, name,
                   ["Red, green and blue shown together." + (" Repeated 2 x 2." if do_tile else " Shown once: do not pan it.")],
                   repeat_marks=do_tile)
        for k, ch in enumerate("RGBA"):
            channel = arr[..., k]
            pic = tiled(channel, side) if do_tile else grey_image(channel).resize((side, side), Image.LANCZOS)
            sheet.cell(left + (k + 1) * (side + gap), y, pic,
                       f"{'Red Green Blue Alpha'.split()[k]} channel",
                       ["Same data as " + entry["channels"][ch] + "."], repeat_marks=do_tile)
        y += side + 30 + 12 + 2 * 18 + 30
    sheet.footer("Alpha never drops below 1/255 in either file, so an importer cannot discard the colour of 'invisible' pixels.")
    return sheet.save(os.path.join(out_dir, "vfx_03_packed_textures.jpg"))


def sheet_flipbook(tex_dir, out_dir, report):
    sheet_arr = load(tex_dir, "T_VFX_PuffLoop_8x8_M")
    grid, frame = kt.FLIPBOOK_GRID, kt.FLIPBOOK_FRAME
    cell, gap, left = 104, 6, 30
    fb = report["flipbook"]
    sheet = Sheet("Effects kit: looping flipbook T_VFX_PuffLoop_8x8_M",
                  "A flipbook is a grid of animation frames in one texture. This one has 64 frames (8 x 8, 128 px each) of a "
                  "soft churning puff. Frames are read left to right, then top to bottom. Frame 63 leads back into frame 0.",
                  1400)
    y0 = sheet.top + 8
    for i in range(grid * grid):
        row, col = divmod(i, grid)
        pic = grey_image(kt.flipbook_frame_from_sheet(sheet_arr, i)).resize((cell, cell), Image.LANCZOS)
        x, y = left + col * (cell + gap), y0 + row * (cell + gap)
        sheet.img.paste(pic, (x, y))
        sheet.draw.text((x + 3, y + 2), str(i), font=F_TINY, fill=MARK)
    # Right-hand panel: the loop point at full size.
    px = left + grid * (cell + gap) + 40
    sheet.draw.text((px, y0 - 4), "The loop point at twice full size", font=F_LABEL, fill=TEXT)
    big = 250
    order = [62, 63, 0, 1]
    for k, i in enumerate(order):
        pic = grey_image(kt.flipbook_frame_from_sheet(sheet_arr, i)).resize((big, big), Image.LANCZOS)
        x = px + (k % 2) * (big + 14)
        y = y0 + 30 + (k // 2) * (big + 40)
        sheet.img.paste(pic, (x, y))
        sheet.draw.text((x, y + big + 6), f"frame {i}", font=F_NOTE, fill=MARK if i in (63, 0) else DIM)
    ny = y0 + 30 + 2 * (big + 40) + 10
    notes = [
        f"Measured change between consecutive frames (mean, in grey levels): {fb['inner_step_min']:.2f} to "
        f"{fb['inner_step_max']:.2f}, average {fb['inner_step_mean']:.2f}.",
        f"Change from frame 63 back to frame 0: {fb['wrap_step']:.2f}, so the loop point is an ordinary step.",
        "The frame the generator would make after frame 63 is identical to frame 0: "
        + ("yes." if fb["frame_after_last_equals_frame_0"] else "NO."),
        f"Brightest pixel on any frame border: {fb['largest_border_value']} (0 means frames cannot bleed into each other).",
    ]
    for note in notes:
        for line in wrap_lines(sheet.draw, note, F_NOTE, 2 * big + 14):
            sheet.draw.text((px, ny), line, font=F_NOTE, fill=DIM)
            ny += 18
        ny += 6
    sheet.bottom = max(ny, y0 + grid * (cell + gap))
    sheet.footer("Made by Art/VFX/make_texture_previews.py. Figures from Art/VFX/reports/textures.json.")
    return sheet.save(os.path.join(out_dir, "vfx_04_flipbook.jpg"))


def shade(noise, threshold, edge_width=0.08):
    """What the master material shows, with the recipe's arithmetic.

    kept = noise - threshold; drawn where kept >= 0 (grey), with a brighter rim
    where kept is small and the threshold is above zero (the erosion front).
    """
    threshold = np.broadcast_to(np.asarray(threshold, dtype=np.float64) * 1.02, noise.shape)
    kept = noise - threshold
    rim = np.clip(1.0 - kept / edge_width, 0.0, 1.0) * np.clip(threshold / edge_width, 0.0, 1.0)
    value = np.where(kept >= 0.0, 150.0 + 105.0 * rim, 12.0)
    return value.astype(np.uint8)


def sheet_erosion(tex_dir, out_dir):
    soft = load(tex_dir, "T_VFX_NoiseSoft_M").astype(np.float64) / 255.0
    streak = load(tex_dir, "T_VFX_NoiseStreak_M").astype(np.float64) / 255.0
    side, gap, left = 290, 22, 30
    sheet = Sheet("Effects kit: what the erosion threshold does",
                  "Effects are solid shapes that dissolve, not see-through fog. A material compares a noise texture with one "
                  "number, the erosion threshold: pixels darker than the threshold are cut away. Raising the number over the "
                  "life of the effect eats the shape away. Dark = cut away, grey = kept, white rim = the erosion front.",
                  1400)
    y = sheet.top
    sheet.cell(left, y, grey_image(soft * 255).resize((side, side), Image.LANCZOS),
               "The noise: T_VFX_NoiseSoft_M", ["Its grey levels are evenly spread, so the threshold removes area at a steady rate."])
    for k, e in enumerate((0.2, 0.4, 0.6, 0.8)):
        pic = grey_image(shade(soft, e)).resize((side, side), Image.LANCZOS)
        sheet.cell(left + (k + 1) * (side + gap), y, pic, f"Erosion {e:.1f}",
                   [f"Kept: {100.0 * float((soft >= e * 1.02).mean()):.0f} % of the area."])
    # Row 2: a strip with a fade towards one end, as the trail meshes have in their vertex colours.
    y2 = y + side + 30 + 12 + 3 * 18 + 26
    strip_w, strip_h = 754, 150
    u = (np.arange(1024) + 0.5) / 1024.0
    fade = np.clip((1.0 - u) / 0.7, 0.0, 1.0)            # the trail ribbon's fade: 1 for 30 %, then down to 0
    tile = np.tile(streak, (1, 2))[::2, :]                # two repeats along U, squeezed across V
    tile = tile[:204, :]
    sheet.draw.text((left, y2), "Soft ends: the mesh's vertex-colour fade raises the threshold. threshold = erosion + (1 - fade); fade is 1 at the head, 0 at the tail",
                    font=F_LABEL, fill=TEXT)
    y2 += 34
    for k, e in enumerate((0.0, 0.2, 0.4, 0.6)):
        pic = grey_image(shade(tile, e + (1.0 - fade[None, :]))).resize((strip_w, strip_h), Image.LANCZOS)
        x = left + (k % 2) * (strip_w + 32)
        yy = y2 + (k // 2) * (strip_h + 30 + 12 + 2 * 18 + 22)
        note = ("Nothing eroded yet: solid at the head, and the tail already breaks up into streaks instead of ending in a straight cut."
                if k == 0 else "Head on the left, tail on the right. The tail goes first; streaks break it up.")
        sheet.cell(x, yy, pic, f"Erosion {e:.1f}", [note])
    sheet.footer("Made by Art/VFX/make_texture_previews.py with the same arithmetic as the master-material recipe in docs/art/vfx-kit.md.")
    return sheet.save(os.path.join(out_dir, "vfx_05_erosion.jpg"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Draw contact sheets of the effects-kit textures.")
    parser.add_argument("--textures", default=DEFAULT_TEXTURES, help="folder with the T_VFX_*.png files")
    parser.add_argument("--out", default=DEFAULT_OUT, help="folder for the preview images")
    args = parser.parse_args(script_args(sys.argv if argv is None else argv))
    if not os.path.exists(REPORT):
        raise SystemExit(f"missing {REPORT}; run Art/VFX/make_textures.py first")
    with open(REPORT, encoding="utf-8") as handle:
        report = json.load(handle)
    os.makedirs(args.out, exist_ok=True)
    sizes = [sheet_noise(args.textures, args.out, report),
             sheet_shapes(args.textures, args.out),
             sheet_packed(args.textures, args.out, report),
             sheet_flipbook(args.textures, args.out, report),
             sheet_erosion(args.textures, args.out)]
    return 0 if max(sizes) <= 400_000 else 1


if __name__ == "__main__":
    sys.exit(main())
