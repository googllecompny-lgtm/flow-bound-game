"""Shared helpers for the arena layout tools.

Reading and writing the JSON files, turning a placement into a footprint or a box, the
180-degree symmetry rule, and the conversion between Unreal space and Blender space.
Imported by generate_layout.py, check_layout.py and build_arena.py; it does nothing when run.

Plain Python 3, no third-party packages, no Blender.

Conventions
  * Layout files are in Unreal space: centimetres, +X forward, +Y right, +Z up.
    Yaw is in degrees; a positive yaw turns +X towards +Y (clockwise seen from above).
  * Every kit piece has its pivot at the bottom centre of its bounding box.
  * A Blender scene is in metres. Unreal (x, y, z) cm is Blender (x/100, -y/100, z/100) m,
    because Unreal's importer flips Y when it reads an FBX written with Blender's default
    axes. An Unreal yaw of a degrees is a Blender Z rotation of -a degrees.
"""

from __future__ import annotations

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_KIT_PATH = os.path.join(HERE, "arena_kit.json")
LAYOUT_DIR = os.path.join(HERE, "layouts")
DEFAULT_LAYOUT_PATH = os.path.join(LAYOUT_DIR, "Arena_Greybox_01.json")
DEFAULT_SCHEMA_PATH = os.path.join(LAYOUT_DIR, "arena_layout.schema.json")

LAYOUT_SCHEMA_NAME = "arena-layout"
LAYOUT_VERSION = 1

# Fields of a kit piece that are copied into every layout file (the rest is build-only).
KIT_FIELDS = (
    "Piece",
    "SizeX",
    "SizeY",
    "SizeZ",
    "Shape",
    "Top",
    "Access",
    "Collision",
    "YawSymmetry",
    "Partner",
    "Material",
)
PLACEMENT_FIELDS = ("Piece", "X", "Y", "Z", "Yaw", "Tag")
SPAWN_FIELDS = ("Id", "X", "Y", "Z", "Yaw")


# ---------------------------------------------------------------------------- files


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def tidy_number(value: float):
    """Whole numbers are written without a decimal point; -0 becomes 0."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if float(value) == int(value):
            return int(value)
        return round(float(value), 4)
    return value


def _dump_flat(item: dict) -> str:
    return json.dumps(item, ensure_ascii=False, separators=(", ", ": "))


def dump_layout(layout: dict) -> str:
    """Stable text form: one kit piece, placement or spawn per line, so diffs stay readable."""
    lines = ["{"]
    keys = list(layout.keys())
    for index, key in enumerate(keys):
        value = layout[key]
        comma = "," if index < len(keys) - 1 else ""
        if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
            lines.append("  %s: [" % json.dumps(key))
            for i, item in enumerate(value):
                lines.append("    %s%s" % (_dump_flat(item), "," if i < len(value) - 1 else ""))
            lines.append("  ]%s" % comma)
        else:
            lines.append("  %s: %s%s" % (json.dumps(key), json.dumps(value, ensure_ascii=False), comma))
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_text_if_changed(path: str, text: str) -> bool:
    """Writes `text` to `path`; returns False when the file already held exactly that text."""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            if handle.read() == text:
                return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return True


# ---------------------------------------------------------------------------- kit


def consumer_kit(kit_file: dict) -> list[dict]:
    """The kit table as layout files carry it: only the fields a level loader needs."""
    table = []
    for piece in kit_file["Pieces"]:
        entry = {}
        for field in KIT_FIELDS:
            if field == "Partner":
                entry[field] = piece.get("Partner", piece["Piece"])
            else:
                entry[field] = piece[field]
        table.append(entry)
    return table


def kit_by_name(kit_table: list[dict]) -> dict[str, dict]:
    return {piece["Piece"]: piece for piece in kit_table}


def is_solid(piece: dict) -> bool:
    """Solid pieces block movement, shots and sight. Decoration does not."""
    return piece.get("Collision", "Box") != "None"


# ---------------------------------------------------------------------------- geometry


def norm_yaw(yaw: float) -> float:
    """Yaw folded into the range 0 <= yaw < 360."""
    folded = math.fmod(float(yaw), 360.0)
    if folded < 0.0:
        folded += 360.0
    if abs(folded - 360.0) < 1e-9:
        folded = 0.0
    return tidy_number(folded)


def is_right_angle(yaw: float) -> bool:
    return abs(norm_yaw(yaw) / 90.0 - round(norm_yaw(yaw) / 90.0)) < 1e-9


def rotated_size(piece: dict, yaw: float) -> tuple[float, float]:
    """Footprint size along world X and Y for a yaw that is a multiple of 90 degrees."""
    quarter_turns = int(round(norm_yaw(yaw) / 90.0)) % 4
    if quarter_turns % 2 == 0:
        return float(piece["SizeX"]), float(piece["SizeY"])
    return float(piece["SizeY"]), float(piece["SizeX"])


def footprint(piece: dict, placement: dict) -> tuple[float, float, float, float]:
    """(x_min, y_min, x_max, y_max) of the piece's bounding box on the ground."""
    size_x, size_y = rotated_size(piece, placement["Yaw"])
    x, y = float(placement["X"]), float(placement["Y"])
    return (x - size_x / 2.0, y - size_y / 2.0, x + size_x / 2.0, y + size_y / 2.0)


def box(piece: dict, placement: dict) -> tuple[float, float, float, float, float, float]:
    """(x_min, y_min, z_min, x_max, y_max, z_max) of the piece's bounding box."""
    x0, y0, x1, y1 = footprint(piece, placement)
    z0 = float(placement["Z"])
    return (x0, y0, z0, x1, y1, z0 + float(piece["SizeZ"]))


def local_to_world(placement: dict, local_x: float, local_y: float) -> tuple[float, float]:
    """A point given in the piece's own X/Y, turned by the placement's yaw and moved to its place."""
    angle = math.radians(float(placement["Yaw"]))
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    return (
        float(placement["X"]) + local_x * cos_a - local_y * sin_a,
        float(placement["Y"]) + local_x * sin_a + local_y * cos_a,
    )


def forward_vector(yaw: float) -> tuple[float, float]:
    angle = math.radians(float(yaw))
    return (math.cos(angle), math.sin(angle))


def rect_gap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """Shortest ground distance between two footprints; 0 when they touch or overlap."""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def rect_overlap_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    depth = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0.0 or depth <= 0.0:
        return 0.0
    return width * depth


# ---------------------------------------------------------------------------- symmetry


def rotate180(item: dict) -> dict:
    """The same placement or spawn turned 180 degrees about the vertical axis through the origin."""
    image = dict(item)
    image["X"] = tidy_number(-float(item["X"]))
    image["Y"] = tidy_number(-float(item["Y"]))
    image["Yaw"] = norm_yaw(float(item["Yaw"]) + 180.0)
    return image


def placement_key(placement: dict, piece: dict) -> tuple:
    """A key that is equal for two placements that put the same shape in the same place.

    A piece that looks the same after a turn of YawSymmetry degrees (a square block after 90,
    a plain wall after 180) gets the same key for those yaws.
    """
    symmetry = float(piece.get("YawSymmetry", 360)) or 360.0
    yaw = math.fmod(norm_yaw(placement["Yaw"]), symmetry)
    if abs(yaw - symmetry) < 1e-6:
        yaw = 0.0
    return (
        placement["Piece"],
        round(float(placement["X"]), 3),
        round(float(placement["Y"]), 3),
        round(float(placement["Z"]), 3),
        round(yaw, 3),
    )


# ---------------------------------------------------------------------------- spaces


def ue_to_blender(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Unreal centimetres to Blender metres."""
    return (x / 100.0, -y / 100.0, z / 100.0)


def blender_to_ue(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Blender metres to Unreal centimetres."""
    return (x * 100.0, -y * 100.0, z * 100.0)


def ue_yaw_to_blender_rz(yaw: float) -> float:
    """Unreal yaw in degrees to a Blender Z rotation in radians."""
    return -math.radians(float(yaw))
