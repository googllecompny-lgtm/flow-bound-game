"""Lay out one labelled preview sheet per third-party source.

What it makes: docs/art/previews/assets/<source>_contact_sheet.jpg for every manifest that
has files in the download cache. A sheet shows

    surfaces        the ball-on-a-floor tiles rendered by render_surface_previews.py
                    (or, if a surface has not been rendered, its flat colour map)
    skies           the flat strips made by the same script
    flat textures   swatches of the images themselves
    sounds          a line of text: how many files, and a few names

Every tile carries its asset id. Sheets are at most 1600 pixels wide and under 400 KB.

Run from anywhere (Python 3.8 or newer with the Pillow package):

    python3 tools/assets/make_contact_sheets.py                 every source with cached files
    python3 tools/assets/make_contact_sheets.py --only kenney   one source (repeatable)
    python3 tools/assets/make_contact_sheets.py --selftest      the sheet of the renderer's self-test

Run render_surface_previews.py first. The output depends only on the cached files, the
tiles and the manifests, so running it twice gives the same sheet. Exit code 0 on success,
1 if there was nothing to show or a picture could not be read, 2 for a usage mistake.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assetlib  # noqa: E402
import previewlib  # noqa: E402
from previewlib import Group  # noqa: E402

SHEET_WIDTH = 1600
MARGIN = 28
GAP = 20
COLUMNS = 3
MAX_BYTES = 400 * 1024
PAPER = (245, 245, 243)
INK = (28, 28, 30)
SOFT = (95, 95, 100)
WARN = (176, 32, 32)
MAX_SWATCHES = 8

FONT_FILES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
)


def load_font(size: int) -> Any:
    from PIL import ImageFont
    for name in FONT_FILES:
        if Path(name).is_file():
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size)      # Pillow 10.1 and newer
    except TypeError:
        return ImageFont.load_default()


def fit(text: str, font: Any, width: int, draw: Any) -> str:
    """Shorten text with '...' until it fits the width."""
    if draw.textlength(text, font=font) <= width:
        return text
    while len(text) > 4 and draw.textlength(text + "...", font=font) > width:
        text = text[:-1]
    return text + "..."


def wrap(text: str, font: Any, width: int, draw: Any) -> List[str]:
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if line and draw.textlength(trial, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


def pick(paths: List[Path], count: int) -> List[Path]:
    """Up to count paths, spread evenly over the sorted list."""
    if len(paths) <= count:
        return paths
    step = (len(paths) - 1) / float(count - 1)
    return [paths[int(round(i * step))] for i in range(count)]


def build_sheet(source_title: str, groups: List[Group], tiles: Dict[str, Dict[str, Any]], tile_dir: Path,
                repeat_m: float, selftest: bool, log: Any) -> Tuple[Optional[Any], int]:
    """Returns (picture, number of pictures that could not be read)."""
    from PIL import Image, ImageDraw

    big, mid, small = load_font(34), load_font(22), load_font(17)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    inner = SHEET_WIDTH - 2 * MARGIN
    cell_w = (inner - (COLUMNS - 1) * GAP) // COLUMNS
    blocks = []  # type: List[Tuple[str, Any]]   ("text"|"image"|"row", payload)
    broken = 0

    def heading(text: str) -> None:
        blocks.append(("gap", 10))
        blocks.append(("text", (text, mid, INK)))

    def note(text: str, colour: Tuple[int, int, int] = SOFT) -> None:
        for line in wrap(text, small, inner, probe):
            blocks.append(("text", (line, small, colour)))

    def open_picture(path: Path, size: Tuple[int, int], crop: bool) -> Optional[Any]:
        nonlocal broken
        try:
            with Image.open(str(path)) as source:
                picture = source.convert("RGB")
        except Exception as error:  # an unreadable third-party picture is reported, not fatal
            broken += 1
            log("  could not read %s: %s" % (path.name, error))
            return None
        if crop:
            scale = max(size[0] / picture.width, size[1] / picture.height)
            picture = picture.resize((max(1, round(picture.width * scale)), max(1, round(picture.height * scale))), Image.LANCZOS)
            left, top = (picture.width - size[0]) // 2, (picture.height - size[1]) // 2
            return picture.crop((left, top, left + size[0], top + size[1]))
        picture.thumbnail(size, Image.LANCZOS)
        return picture

    def grid(entries: List[Tuple[Any, str, str]], height: int) -> None:
        """entries: (picture or None, label, small print)."""
        for start in range(0, len(entries), COLUMNS):
            blocks.append(("row", (entries[start:start + COLUMNS], height)))

    blocks.append(("text", ("%s: preview sheet" % source_title, big, INK)))
    if selftest:
        note("SELF-TEST. Every picture on this sheet was drawn by the preview tool to test itself. "
             "Nothing here is a third-party asset.", WARN)
    else:
        dates = sorted(set(g.retrieved for g in groups))
        note("All items CC0. Files retrieved %s. Each tile is labelled with the asset's id from the manifest."
             % (dates[0] if len(dates) == 1 else "%s to %s" % (dates[0], dates[-1])))

    surfaces = [g for g in groups if g.kind == "surface"]
    if surfaces:
        heading("Surfaces")
        lit = sorted(set(t.get("lit_by", "") for t in tiles.values() if t.get("kind") == "surface" and t.get("lit_by")))
        note("The ball is 1 m across. The striped post is 1.8 m tall, about a character's height, in 45 cm stripes. "
             "The texture repeats about every %.1f m. Lit by: %s." % (repeat_m, ", ".join(lit) or "not rendered"))
        entries = []
        for group in surfaces:
            tile = tiles.get(group.label)
            height = cell_w * 3 // 4
            if tile is not None and (tile_dir / tile["tile"]).is_file():
                picture = open_picture(tile_dir / tile["tile"], (cell_w, height), True)
                detail = "maps: " + ", ".join(m.replace("_", " ") for m in sorted(group.maps))
            else:
                picture = open_picture(group.maps["colour"], (cell_w, height), True)
                detail = "flat colour map only (not rendered yet)"
            entries.append((picture, group.label, detail))
        grid(entries, cell_w * 3 // 4)

    skies = [g for g in groups if g.kind == "sky"]
    if skies:
        heading("Skies (360-degree panoramas, shown flat)")
        entries = []
        for group in skies:
            tile = tiles.get(group.label)
            picture = None
            if tile is not None and (tile_dir / tile["tile"]).is_file():
                picture = open_picture(tile_dir / tile["tile"], (cell_w, cell_w // 2), True)
            entries.append((picture, group.label, group.sky.name if picture is not None else "not rendered yet"))
        grid(entries, cell_w // 2)

    flats = [g for g in groups if g.kind == "flat"]
    swatch = (inner - (MAX_SWATCHES - 1) * 10) // MAX_SWATCHES
    for group in flats:
        heading("Flat textures: %s" % group.label)
        chosen = pick(group.images, MAX_SWATCHES)
        note("%d image file(s); %s shown." % (len(group.images), "all" if len(chosen) == len(group.images) else "%d" % len(chosen)))
        pictures = [(open_picture(path, (swatch, swatch), True), path.name) for path in chosen]
        blocks.append(("swatches", (pictures, swatch)))

    sounds = [g for g in groups if g.kind == "sounds"]
    if sounds:
        heading("Sounds (nothing to show; listed for the record)")
        for group in sounds:
            names = [p.name for p in group.sounds]
            kinds = sorted(set(p.suffix.lower() for p in group.sounds))
            note("%s: %d sound file(s) (%s), for example %s." % (group.label, len(names), ", ".join(kinds), ", ".join(names[:4])), INK)

    others = [g for g in groups if g.kind == "other"]
    if others:
        heading("Other files")
        for group in others:
            note("%s: %d file(s), none of a kind this sheet can show." % (group.label, len(group.files)), INK)

    # Measure, then draw.
    def block_height(kind: str, payload: Any) -> int:
        if kind == "gap":
            return payload
        if kind == "text":
            return int(payload[1].size * 1.45)
        if kind == "row":
            return payload[1] + 58
        return payload[1] + 34  # swatches

    total = 2 * MARGIN + sum(block_height(kind, payload) for kind, payload in blocks)
    sheet = Image.new("RGB", (SHEET_WIDTH, total), PAPER)
    draw = ImageDraw.Draw(sheet)
    y = MARGIN
    for kind, payload in blocks:
        if kind == "text":
            draw.text((MARGIN, y), payload[0], font=payload[1], fill=payload[2])
        elif kind == "row":
            entries, height = payload
            for column, (picture, label, detail) in enumerate(entries):
                x = MARGIN + column * (cell_w + GAP)
                if picture is not None:
                    sheet.paste(picture, (x, y))
                else:
                    draw.rectangle((x, y, x + cell_w - 1, y + height - 1), fill=(214, 214, 212), outline=SOFT)
                    draw.text((x + 14, y + 12), "no picture", font=small, fill=SOFT)
                draw.text((x, y + height + 4), fit(label, mid, cell_w, draw), font=mid, fill=INK)
                draw.text((x, y + height + 31), fit(detail, small, cell_w, draw), font=small, fill=SOFT)
        elif kind == "swatches":
            pictures, size = payload
            for column, (picture, name) in enumerate(pictures):
                x = MARGIN + column * (size + 10)
                if picture is not None:
                    sheet.paste(picture, (x, y))
                    draw.rectangle((x, y, x + size - 1, y + size - 1), outline=(170, 170, 170))
                draw.text((x, y + size + 5), fit(name, small, size, draw), font=small, fill=SOFT)
        y += block_height(kind, payload)
    return sheet, broken


def save_under_limit(sheet: Any, target: Path) -> int:
    """Save as JPEG, lowering quality and then size until the file is under the limit."""
    from PIL import Image
    target.parent.mkdir(parents=True, exist_ok=True)
    picture = sheet
    while True:
        for quality in (85, 80, 74, 68, 62):
            buffer = io.BytesIO()
            picture.save(buffer, "JPEG", quality=quality, optimize=True)
            if buffer.tell() <= MAX_BYTES:
                target.write_bytes(buffer.getvalue())
                return buffer.tell()
        picture = picture.resize((int(picture.width * 0.85), int(picture.height * 0.85)), Image.LANCZOS)


def run(argv: Optional[List[str]] = None, log: Any = print) -> int:
    parser = argparse.ArgumentParser(description="Lay out one labelled preview sheet per third-party source.")
    parser.add_argument("--only", action="append", metavar="SOURCE")
    parser.add_argument("--selftest", action="store_true", help="make the sheet of render_surface_previews.py --selftest")
    parser.add_argument("--manifests", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--tiles", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=previewlib.WORK_DIR)
    parser.add_argument("--out", type=Path, default=previewlib.PREVIEW_DIR)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0
    try:
        import PIL  # noqa: F401
    except ImportError:
        log("ERROR: this tool needs the Pillow package (pip install Pillow).")
        return 2

    if args.selftest:
        root = args.work / "selftest"
        manifest_dir, cache, tile_dir = root / "manifests", root / "cache", root / "previews"
        policy = assetlib.Policy()
        if not manifest_dir.is_dir():
            log("ERROR: no self-test files in %s. Run render_surface_previews.py --selftest first." % root)
            return 1
    else:
        manifest_dir = args.manifests or assetlib.MANIFEST_DIR
        cache = args.cache or assetlib.CACHE_DIR
        tile_dir = args.tiles or (args.work / "previews")
        policy = assetlib.Policy.load()
    manifests, problems = assetlib.load_manifests(manifest_dir, policy)
    for problem in problems:
        log(str(problem))
    if assetlib.has_errors(problems):
        log("No sheet made: fix the manifest errors above first.")
        return 1
    chosen, unknown = assetlib.select_manifests(manifests, args.only)
    if unknown:
        log("ERROR: no manifest is called %s" % ", ".join(unknown))
        return 2

    groups = previewlib.collect_groups(chosen, cache)
    index = previewlib.read_tile_index(tile_dir)
    made = 0
    broken_total = 0
    for manifest in chosen:
        mine = [g for g in groups if g.source == manifest.stem]
        if not mine:
            log("%s: no files in the cache, no sheet." % manifest.stem)
            continue
        tiles = dict((t["id"], t) for t in index if t.get("source") == manifest.stem)
        sheet, broken = build_sheet(manifest.source, mine, tiles, tile_dir, previewlib.REPEAT_M, args.selftest, log)
        broken_total += broken
        target = args.out / ("%s_contact_sheet.jpg" % previewlib.safe_name(manifest.stem))
        size = save_under_limit(sheet, target)
        made += 1
        log("%s: %d asset(s) on %s (%d x %d pixels, %d KB)" % (
            manifest.stem, len(mine), target.name, sheet.width, sheet.height, size // 1024))
    if not made:
        log("Nothing to show: no manifest item is in the cache yet. Pin and fetch files first "
            "(see tools/assets/README.md), or use --selftest.")
        return 1
    return 1 if broken_total else 0


if __name__ == "__main__":
    sys.exit(run())
