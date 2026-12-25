"""Builds the full arena layout file from its hand-written half.

Reads   layouts/<Name>.half.json   (side A plus the shared pieces) and arena_kit.json,
writes  layouts/<Name>.json        (both sides; the file that Unreal, Blender and the checker read).

Side B is side A turned 180 degrees about the vertical axis through the centre of the arena:
(X, Y, Yaw) becomes (-X, -Y, Yaw + 180). A piece that would land exactly on a piece already
there (for example one that sits on the centre) is not added twice. A piece with a Partner in
the kit (the side markers) is swapped for its partner on the other side.

Plain Python 3, no third-party packages, no Blender. Safe to re-run: the output is the same
text every time and is only rewritten when it changes.

Run from anywhere:
    python3 Art/Arena/generate_layout.py
    python3 Art/Arena/generate_layout.py --half other.half.json --out other.json
    python3 Art/Arena/generate_layout.py --check     (exit code 1 if the full file is stale)
"""

from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import arena_layout as al  # noqa: E402

DEFAULT_HALF_PATH = os.path.join(al.LAYOUT_DIR, "Arena_Greybox_01.half.json")
HALF_SCHEMA_NAME = "arena-layout-half"
SUPPORTED_SYMMETRY = ("Rotate180", "None")


class HalfLayoutError(ValueError):
    """The half file is malformed."""


def expand_item(item: dict, index: int) -> list[dict]:
    """One item of the half file becomes one placement, or a row or grid of them."""
    for field in ("Piece", "X", "Y", "Z", "Yaw"):
        if field not in item:
            raise HalfLayoutError("item %d has no '%s'" % (index, field))
    count_x = int(item.get("CountX", 1))
    count_y = int(item.get("CountY", 1))
    step_x = float(item.get("StepX", 0))
    step_y = float(item.get("StepY", 0))
    if count_x < 1 or count_y < 1:
        raise HalfLayoutError("item %d: CountX and CountY must be at least 1" % index)
    if (count_x > 1 and step_x == 0) or (count_y > 1 and step_y == 0):
        raise HalfLayoutError("item %d: a count above 1 needs a step" % index)
    placements = []
    for i in range(count_x):
        for j in range(count_y):
            placements.append(
                {
                    "Piece": item["Piece"],
                    "X": al.tidy_number(float(item["X"]) + i * step_x),
                    "Y": al.tidy_number(float(item["Y"]) + j * step_y),
                    "Z": al.tidy_number(float(item["Z"])),
                    "Yaw": al.norm_yaw(item["Yaw"]),
                }
            )
    return placements


def build_layout(half: dict, kit_file: dict, half_file_name: str) -> dict:
    """The full layout as a dictionary, in the order it is written to disk."""
    if half.get("Schema") != HALF_SCHEMA_NAME:
        raise HalfLayoutError("expected Schema '%s'" % HALF_SCHEMA_NAME)
    symmetry = half.get("Symmetry", "Rotate180")
    if symmetry not in SUPPORTED_SYMMETRY:
        raise HalfLayoutError("Symmetry '%s' is not supported; use one of %s" % (symmetry, ", ".join(SUPPORTED_SYMMETRY)))

    kit_table = al.consumer_kit(kit_file)
    kit = al.kit_by_name(kit_table)

    placements: list[dict] = []
    seen: set[tuple] = set()
    used_pieces: set[str] = set()

    def add(placement: dict, tag: str, where: str) -> bool:
        piece = kit.get(placement["Piece"])
        if piece is None:
            raise HalfLayoutError("%s uses the unknown piece '%s'" % (where, placement["Piece"]))
        key = al.placement_key(placement, piece)
        if key in seen:
            return False
        seen.add(key)
        used_pieces.add(placement["Piece"])
        entry = {field: placement[field] for field in ("Piece", "X", "Y", "Z", "Yaw")}
        entry["Tag"] = tag
        placements.append(entry)
        return True

    for index, item in enumerate(half.get("Items", [])):
        tag = str(item.get("Tag", "Piece"))
        sided = bool(item.get("Sided", True))
        expanded = expand_item(item, index)
        for placement in expanded:
            if not add(placement, ("A." + tag) if sided else tag, "item %d" % index):
                raise HalfLayoutError("item %d repeats a placement that is already listed: %r" % (index, placement))
        if symmetry == "Rotate180":
            for placement in expanded:
                image = al.rotate180(placement)
                partner = kit[placement["Piece"]].get("Partner", placement["Piece"])
                if partner not in kit:
                    raise HalfLayoutError("piece '%s' names the unknown partner '%s'" % (placement["Piece"], partner))
                image["Piece"] = partner
                add(image, ("B." + tag) if sided else tag, "item %d (other side)" % index)

    spawn = half.get("Spawn")
    if not spawn:
        raise HalfLayoutError("the half file has no Spawn")
    spawn_a = {
        "Id": str(spawn.get("Id", "A")),
        "X": al.tidy_number(float(spawn["X"])),
        "Y": al.tidy_number(float(spawn["Y"])),
        "Z": al.tidy_number(float(spawn["Z"])),
        "Yaw": al.norm_yaw(spawn["Yaw"]),
    }
    spawns = [spawn_a]
    if symmetry == "Rotate180":
        spawn_b = al.rotate180(spawn_a)
        spawn_b["Id"] = str(half.get("OtherSpawnId", "B"))
        spawns.append(spawn_b)

    floor_boxes = [
        al.footprint(kit[p["Piece"]], p) for p in placements if kit[p["Piece"]]["Access"] == "Floor"
    ]
    if not floor_boxes:
        raise HalfLayoutError("the layout has no floor piece")

    layout = {
        "Schema": al.LAYOUT_SCHEMA_NAME,
        "Version": al.LAYOUT_VERSION,
        "Name": half["Name"],
        "Note": "Generated by generate_layout.py from %s. Do not edit by hand: change the half file and run the generator." % half_file_name,
        "Units": "cm",
        "Axes": "Unreal space: +X forward, +Y right, +Z up. Yaw in degrees; positive yaw turns +X towards +Y. A spawn's Z is the floor under the feet.",
        "Pivot": "Bottom centre of the piece's bounding box (SizeX by SizeY by SizeZ before yaw).",
        "Symmetry": symmetry,
        "GridXY": al.tidy_number(half.get("GridXY", 100)),
        "GridZ": al.tidy_number(half.get("GridZ", 20)),
        "BoundsMinX": al.tidy_number(min(b[0] for b in floor_boxes)),
        "BoundsMinY": al.tidy_number(min(b[1] for b in floor_boxes)),
        "BoundsMaxX": al.tidy_number(max(b[2] for b in floor_boxes)),
        "BoundsMaxY": al.tidy_number(max(b[3] for b in floor_boxes)),
        "Kit": [piece for piece in kit_table if piece["Piece"] in used_pieces],
        "Placements": placements,
        "Spawns": spawns,
    }
    return layout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the full arena layout from its half.")
    parser.add_argument("--half", default=DEFAULT_HALF_PATH, help="hand-written half layout")
    parser.add_argument("--kit", default=al.DEFAULT_KIT_PATH, help="kit definition file")
    parser.add_argument("--out", default=None, help="output file (default: the half file's name without .half)")
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if the output file is out of date")
    args = parser.parse_args(argv)

    half = al.load_json(args.half)
    kit_file = al.load_json(args.kit)
    out_path = args.out
    if out_path is None:
        base = os.path.basename(args.half)
        if base.endswith(".half.json"):
            base = base[: -len(".half.json")] + ".json"
        else:
            base = os.path.splitext(base)[0] + ".full.json"
        out_path = os.path.join(os.path.dirname(os.path.abspath(args.half)), base)

    try:
        layout = build_layout(half, kit_file, os.path.basename(args.half))
    except HalfLayoutError as error:
        print("ERROR: %s" % error)
        return 2
    text = al.dump_layout(layout)

    if args.check:
        current = ""
        if os.path.exists(out_path):
            with open(out_path, "r", encoding="utf-8") as handle:
                current = handle.read()
        if current != text:
            print("STALE: %s does not match %s. Run generate_layout.py." % (out_path, args.half))
            return 1
        print("OK: %s is up to date (%d placements)." % (out_path, len(layout["Placements"])))
        return 0

    changed = al.write_text_if_changed(out_path, text)
    print("%s %s: %d placements, %d piece types, %d spawns." % (
        "Wrote" if changed else "Unchanged", out_path, len(layout["Placements"]), len(layout["Kit"]), len(layout["Spawns"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
